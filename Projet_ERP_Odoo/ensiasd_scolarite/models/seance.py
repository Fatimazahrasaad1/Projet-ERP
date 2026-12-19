from odoo import api, fields, models
from odoo.exceptions import ValidationError

JOURS = [('lundi', 'Lundi'), ('mardi', 'Mardi'), ('mercredi', 'Mercredi'),
         ('jeudi', 'Jeudi'), ('vendredi', 'Vendredi'), ('samedi', 'Samedi')]


class Seance(models.Model):
    _name = 'ensiasd.seance'
    _description = "Séance d'enseignement"
    _order = 'jour, h_debut'

    module_id = fields.Many2one('ensiasd.module', string='Module', required=True)
    filiere_id = fields.Many2one(related='module_id.filiere_id', store=True)
    prof_id = fields.Many2one('hr.employee', string='Professeur', required=True)
    jour = fields.Selection(JOURS, required=True)
    h_debut = fields.Float('Début', required=True)
    h_fin = fields.Float('Fin', required=True)
    salle = fields.Char('Salle')
    type = fields.Selection([('CM', 'CM'), ('TD', 'TD'), ('TP', 'TP')], required=True)
    groupe = fields.Selection([('G1', 'G1'), ('G2', 'G2')], help="Vide = toute la filière")

    @api.constrains('jour', 'h_debut', 'h_fin', 'prof_id', 'salle', 'module_id', 'groupe')
    def _check_conflicts(self):
        for r in self:
            if r.h_fin <= r.h_debut:
                raise ValidationError("L'heure de fin doit être après l'heure de début.")
            others = self.search([
                ('id', '!=', r.id), ('jour', '=', r.jour),
                ('h_debut', '<', r.h_fin), ('h_fin', '>', r.h_debut)])
            for o in others:
                if o.prof_id == r.prof_id:
                    raise ValidationError("Conflit : le professeur %s est déjà occupé sur ce créneau."
                                          % r.prof_id.name)
                if r.salle and o.salle and o.salle == r.salle:
                    raise ValidationError("Conflit : la salle %s est déjà occupée sur ce créneau." % r.salle)
                if o.filiere_id == r.filiere_id and (not r.groupe or not o.groupe or r.groupe == o.groupe):
                    raise ValidationError("Conflit : la filière/le groupe a déjà une séance sur ce créneau.")
