from odoo import api, fields, models
from odoo.exceptions import ValidationError


class Epreuve(models.Model):
    _name = 'ensiasd.epreuve'
    _description = 'Contrôle ou examen'
    _order = 'date_debut'

    type = fields.Selection([('controle', 'Contrôle'), ('examen', 'Examen')], required=True, default='controle')
    module_id = fields.Many2one('ensiasd.module', string='Module', required=True)
    filiere_id = fields.Many2one(related='module_id.filiere_id', store=True)
    date_debut = fields.Datetime('Début', required=True)
    date_fin = fields.Datetime('Fin', required=True)
    salle = fields.Char('Salle(s)')
    responsable_id = fields.Many2one('hr.employee', string='Responsable')
    surveillant1_id = fields.Many2one('hr.employee', string='Surveillant 1')
    surveillant2_id = fields.Many2one('hr.employee', string='Surveillant 2')

    @api.constrains('date_debut', 'date_fin', 'surveillant1_id', 'surveillant2_id')
    def _check_epreuve(self):
        for r in self:
            if r.date_fin <= r.date_debut:
                raise ValidationError("La fin doit être après le début.")
            if r.surveillant1_id and r.surveillant1_id == r.surveillant2_id:
                raise ValidationError("Les deux surveillants doivent être différents.")

    @api.depends('type', 'module_id')
    def _compute_display_name(self):
        for r in self:
            r.display_name = "%s - %s" % (dict(self._fields['type'].selection).get(r.type, ''),
                                          r.module_id.display_name or '')
