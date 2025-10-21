# Copyright 2025 Sebastien Alix <https://github.com/sebalix>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class OdooModuleBranchModelMethod(models.Model):
    _name = "odoo.module.branch.model.method"
    _description = "Odoo method found in a scanned module"

    module_branch_model_id = fields.Many2one(
        comodel_name="odoo.module.branch.model",
        ondelete="cascade",
        string="Model",
        required=True,
        index=True,
    )
    name = fields.Char(required=True, index=True)
    data = fields.Serialized()
    signature = fields.Char(compute="_compute_signature", store=True)
    full_repr = fields.Text(compute="_compute_full_repr", store=True)

    @api.depends("data")
    def _compute_signature(self):
        for rec in self:
            signature = ", ".join(rec.data.get("signature", []))
            rec.signature = f"{rec.name}({signature})"

    @api.depends("data", "signature")
    def _compute_full_repr(self):
        for rec in self:
            decorators = "\n@".join(rec.data.get("decorators", [])).strip()
            if decorators:
                decorators = f"@{decorators}\n"
            rec.full_repr = f"{decorators}{rec.signature}"
