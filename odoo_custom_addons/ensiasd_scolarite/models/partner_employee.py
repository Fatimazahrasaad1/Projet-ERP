import re
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_student = fields.Boolean('Étudiant')
    cne = fields.Char('CNE', index=True)
    sexe = fields.Selection([('M', 'Masculin'), ('F', 'Féminin')])
    date_naissance = fields.Date('Date de naissance')
    filiere_id = fields.Many2one('ensiasd.filiere', string='Filière')
    groupe = fields.Selection([('G1', 'Groupe 1'), ('G2', 'Groupe 2')])

    @api.constrains('cne')
    def _check_cne(self):
        for r in self:
            if r.cne and self.search_count([('cne', '=', r.cne), ('id', '!=', r.id)]):
                raise ValidationError("Le CNE doit être unique : %s" % r.cne)

    @api.constrains('email')
    def _check_email_format(self):
        for r in self:
            if r.is_student and r.email and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', r.email):
                raise ValidationError("Format d'email invalide : %s" % r.email)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    code_prof = fields.Char('Code professeur', index=True)
    grade = fields.Selection([('PA', 'Professeur Assistant'), ('PH', 'Professeur Habilité'),
                              ('PES', "Professeur de l'Enseignement Supérieur")])
    bureau = fields.Char('Bureau')

    @api.constrains('code_prof')
    def _check_code_prof(self):
        for r in self:
            if r.code_prof and self.search_count([('code_prof', '=', r.code_prof), ('id', '!=', r.id)]):
                raise ValidationError("Le code professeur doit être unique : %s" % r.code_prof)
