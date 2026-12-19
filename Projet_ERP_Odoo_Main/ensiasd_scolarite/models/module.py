from odoo import fields, models, api
from odoo.exceptions import ValidationError


class Module(models.Model):
    _name = 'ensiasd.module'
    _description = "Module d'enseignement"
    _rec_name = 'code'

    code = fields.Char('Code', required=True, index=True)
    name = fields.Char('Intitulé', required=True)
    parent_code = fields.Char('Module parent')
    semestre = fields.Char('Semestre')
    volume_horaire = fields.Float('Volume horaire (h)')
    coefficient = fields.Float('Coefficient', default=1.0)
    filiere_id = fields.Many2one('ensiasd.filiere', string='Filière', required=True)
    responsable_id = fields.Many2one('hr.employee', string='Professeur responsable')
    prof_ids = fields.Many2many('hr.employee', 'ensiasd_module_prof_rel', 'module_id', 'prof_id',
                                string='Professeurs')

    @api.constrains('code')
    def _check_code_unique(self):
        for r in self:
            if self.search_count([('code', '=', r.code), ('id', '!=', r.id)]):
                raise ValidationError("Le code module doit être unique : %s" % r.code)

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for r in self:
            r.display_name = "%s - %s" % (r.code, r.name)
