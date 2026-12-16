from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Filiere(models.Model):
    _name = 'ensiasd.filiere'
    _description = 'Filière'
    _rec_name = 'code'

    code = fields.Char('Code', required=True, index=True)
    name = fields.Char('Intitulé', required=True)
    semestre = fields.Char('Semestre')
    annee = fields.Char('Année universitaire')
    student_ids = fields.One2many('res.partner', 'filiere_id', string='Étudiants')
    module_ids = fields.One2many('ensiasd.module', 'filiere_id', string='Modules')
    effectif = fields.Integer('Effectif', compute='_compute_effectif')

    @api.depends('student_ids')
    def _compute_effectif(self):
        for r in self:
            r.effectif = len(r.student_ids)

    @api.constrains('code')
    def _check_code_unique(self):
        for r in self:
            if self.search_count([('code', '=', r.code), ('id', '!=', r.id)]):
                raise ValidationError("Le code filière doit être unique : %s" % r.code)
