# Copyright 2025 Sebastien Alix <https://github.com/sebalix>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import fields, models


class OdooModuleBranchModelField(models.Model):
    _name = "odoo.module.branch.model.field"
    _description = "Odoo field found in a scanned module"

    module_branch_model_id = fields.Many2one(
        comodel_name="odoo.module.branch.model",
        ondelete="cascade",
        string="Model",
        required=True,
        index=True,
    )
    name = fields.Char(required=True, index=True)
    data = fields.Serialized()
    field_type = fields.Char(string="Type", required=True, index=True)

    def _to_dict(self):
        self.ensure_one()
        return {
            "name": self.name,
            "field_type": self.field_type,
        }
