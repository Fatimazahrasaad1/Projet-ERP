from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Note(models.Model):
    _name = 'ensiasd.note'
    _description = 'Note'

    student_id = fields.Many2one('res.partner', string='Étudiant', required=True,
                                 domain=[('is_student', '=', True)])
    module_id = fields.Many2one('ensiasd.module', string='Module', required=True)
    filiere_id = fields.Many2one(related='module_id.filiere_id', store=True)
    note_controle = fields.Float('Contrôle', digits=(4, 2))
    note_examen = fields.Float('Examen', digits=(4, 2))
    absent = fields.Boolean('Absent / non validé')
    note_finale = fields.Float('Note finale', digits=(4, 2), compute='_compute_final', store=True)

    @api.depends('note_controle', 'note_examen', 'absent')
    def _compute_final(self):
        for r in self:
            r.note_finale = 0.0 if r.absent else round(0.4 * r.note_controle + 0.6 * r.note_examen, 2)

    @api.constrains('note_controle', 'note_examen')
    def _check_range(self):
        for r in self:
            for v in (r.note_controle, r.note_examen):
                if v < 0 or v > 20:
                    raise ValidationError("Une note doit être comprise entre 0 et 20.")

    @api.constrains('student_id', 'module_id')
    def _check_unique(self):
        for r in self:
            if self.search_count([('student_id', '=', r.student_id.id),
                                  ('module_id', '=', r.module_id.id), ('id', '!=', r.id)]):
                raise ValidationError("Une seule note par étudiant et par module.")
