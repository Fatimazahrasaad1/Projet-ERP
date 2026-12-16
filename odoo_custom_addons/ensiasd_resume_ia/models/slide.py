import base64
import io
import logging
import re

import requests

from odoo import fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

CHUNK = 9000          # caractères par morceau envoyé à l'IA
MAX_TOTAL = 60000     # limite de texte traité par support

SYSTEM_PROMPT = (
    "Tu es un assistant pédagogique. Tu résumes des supports de cours universitaires en français. "
    "Tu n'inventes rien : tu t'appuies uniquement sur le texte fourni."
)
RESUME_PROMPT = (
    "Résume le cours ci-dessous pour un étudiant. Structure la réponse ainsi :\n"
    "1. Idée générale (2-3 phrases)\n2. Notions et définitions clés (liste)\n"
    "3. Points à retenir pour l'examen (liste)\n\nCOURS :\n%s"
)
MERGE_PROMPT = (
    "Voici des résumés partiels d'un même cours. Fusionne-les en un seul résumé cohérent, "
    "avec la structure : 1. Idée générale, 2. Notions et définitions clés, "
    "3. Points à retenir pour l'examen.\n\nRÉSUMÉS PARTIELS :\n%s"
)


class Slide(models.Model):
    _inherit = 'slide.slide'

    module_id = fields.Many2one('ensiasd.module', string="Module d'enseignement")
    resume_ia = fields.Text("Résumé IA")
    resume_date = fields.Datetime("Généré le", readonly=True)
    resume_modele = fields.Char("Modèle d'IA utilisé", readonly=True)

    # ---------- extraction du texte ----------
    @staticmethod
    def _to_bytes(val):
        """Convertit n'importe quelle valeur binaire d'Odoo en octets."""
        if val is None or val is False:
            return b''
        if isinstance(val, (bytes, bytearray)):
            return bytes(val)
        if isinstance(val, str):
            return val.encode()
        for attr in ('raw', 'content', 'data'):
            v = getattr(val, attr, None)
            if isinstance(v, (bytes, bytearray)):
                return bytes(v)
        try:
            return memoryview(val).tobytes()
        except Exception:
            pass
        try:
            return bytes(val)
        except Exception:
            return b''

    @staticmethod
    def _find_doc(raw):
        """Retourne les octets du document si c'est un PDF ou un DOCX, sinon None."""
        if not raw:
            return None
        i = raw[:1024].find(b'%PDF')
        if i >= 0:
            return raw[i:]
        if raw[:2] == b'PK':
            return raw
        return None

    def _get_file_bytes(self):
        """Retourne les octets du PDF/DOCX, quelle que soit la façon dont Odoo
        renvoie le champ binaire (octets bruts, base64 ou objet BinaryValue)."""
        self.ensure_one()
        values = []  # (label, octets)
        atts = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'slide.slide'), ('res_id', '=', self.id),
            ('res_field', '=', 'binary_content')])
        for att in atts:
            try:
                values.append(('attachment', self._to_bytes(att.raw)))
            except Exception:
                continue
        for fname in ('binary_content', 'datas'):
            if fname in self._fields:
                try:
                    values.append((fname, self._to_bytes(self[fname])))
                except Exception:
                    continue
        heads = []
        for label, val in values:
            if not val:
                continue
            tries = [val]  # 1) tel quel
            try:
                tries.append(base64.b64decode(val, validate=True))  # 2) base64 strict
            except Exception:
                pass
            for raw in tries:
                doc = self._find_doc(raw)
                if doc:
                    return doc
            heads.append('%s=%r' % (label, val[:12]))
        if heads:
            _logger.warning("Aucun PDF/DOCX reconnu. Debuts: %s", '; '.join(heads))
            raise UserError("Fichier non reconnu comme PDF ou DOCX (%s)." % '; '.join(heads))
        return b''

    def _extract_text(self):
        raw = self._get_file_bytes()
        if not raw:
            raise UserError("Aucun fichier trouvé sur ce support. Déposez d'abord un PDF ou un DOCX.")
        text = ''
        if raw[:4] == b'%PDF':
            try:
                from pypdf import PdfReader
            except ImportError:
                from PyPDF2 import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            text = '\n'.join((p.extract_text() or '') for p in reader.pages)
        elif raw[:2] == b'PK':
            try:
                import docx
                d = docx.Document(io.BytesIO(raw))
                text = '\n'.join(p.text for p in d.paragraphs)
            except Exception:
                raise UserError("Format non pris en charge (installez python-docx pour les .docx).")
        else:
            raise UserError("Format non pris en charge (PDF ou DOCX uniquement).")
        # BNF7 : pas de données personnelles envoyées à l'IA
        text = re.sub(r'[\w\.-]+@[\w\.-]+\.\w+', '[email]', text)
        text = re.sub(r'(\+?\d[\d\s\.-]{8,}\d)', '[tel]', text)
        text = re.sub(r'[ \t]+', ' ', text).strip()
        if len(text) < 200:
            raise UserError("Texte insuffisant (PDF scanné ?). Un OCR serait nécessaire.")
        return text[:MAX_TOTAL]

    # ---------- appel au modèle ----------
    def _ia_param(self, key):
        # lecture directe (get_param n'existe plus tel quel dans Odoo 20)
        rec = self.env['ir.config_parameter'].sudo().search([('key', '=', key)], limit=1)
        return (rec.value or '').strip() if rec else ''

    def _call_llm(self, prompt):
        url = self._ia_param('ensiasd_resume_ia.api_url')
        key = self._ia_param('ensiasd_resume_ia.api_key')
        model = self._ia_param('ensiasd_resume_ia.model')
        if not url or not model:
            raise UserError("Configurez ensiasd_resume_ia.api_url et ensiasd_resume_ia.model "
                            "dans Paramètres > Technique > Paramètres système.")
        headers = {'Content-Type': 'application/json'}
        if key:
            headers['Authorization'] = 'Bearer %s' % key
        payload = {
            'model': model,
            'temperature': 0.2,
            'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                         {'role': 'user', 'content': prompt}],
        }
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=300)
            r.raise_for_status()
            return r.json()['choices'][0]['message']['content'].strip(), model
        except Exception as e:
            _logger.exception("Erreur appel IA")
            raise UserError("Appel au modèle d'IA impossible : %s" % e)

    def action_generate_resume(self):
        user = self.env.user
        if not (user.has_group('ensiasd_scolarite.group_prof')
                or user.has_group('ensiasd_scolarite.group_admin')):
            raise UserError("Seuls les professeurs et l'administration peuvent générer un résumé.")
        for slide in self:
            text = slide._extract_text()
            chunks = [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)]
            if len(chunks) == 1:
                resume, model = slide._call_llm(RESUME_PROMPT % chunks[0])
            else:
                partials = []
                for c in chunks:
                    p, model = slide._call_llm(RESUME_PROMPT % c)
                    partials.append(p)
                resume, model = slide._call_llm(MERGE_PROMPT % '\n\n---\n\n'.join(partials))
            slide.write({
                'resume_ia': resume,
                'resume_date': fields.Datetime.now(),
                'resume_modele': model,
            })
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': 'Résumé IA', 'message': 'Résumé généré et enregistré.',
                       'type': 'success', 'sticky': False},
        }
