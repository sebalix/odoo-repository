# Copyright 2025 Sebastien Alix <https://github.com/sebalix>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class OdooModuleBranchModelMethod(models.Model):
    _name = "odoo.module.branch.model.method"
    _description = "Odoo method found in a scanned module"
    _order = "odoo_model_name, name"

    module_branch_model_id = fields.Many2one(
        comodel_name="odoo.module.branch.model",
        ondelete="cascade",
        string="Model",
        required=True,
        index=True,
    )
    odoo_model_name = fields.Char(
        related="module_branch_model_id.odoo_model_name",
        string="Model name",
        required=True,
        store=True,
        precompute=True,
        index=True,
    )
    odoo_version_id = fields.Many2one(
        related="module_branch_model_id.odoo_version_id",
        string="Odoo Version",
        required=True,
        store=True,
        precompute=True,
        index=True,
    )
    module_name = fields.Char(
        related="module_branch_model_id.module_name",
        string="Module",
        required=True,
        store=True,
        precompute=True,
        index=True,
    )
    display_name = fields.Char(
        compute="_compute_display_name",
        store=True,
        index=True,
    )
    name = fields.Char(required=True, index=True)
    data = fields.Serialized()
    signature = fields.Char(compute="_compute_signature", store=True)
    code = fields.Text(compute="_compute_code")

    @api.depends("odoo_model_name", "name")
    def _compute_display_name(self):
        for rec in self:
            model_name = rec.odoo_model_name
            rec.display_name = f"<{model_name}>.{rec.name}"

    @api.depends("data")
    def _compute_signature(self):
        for rec in self:
            signature = ", ".join(rec.data.get("signature", []))
            rec.signature = f"{rec.name}({signature})"

    @api.depends("data")
    def _compute_code(self):
        for rec in self:
            decorators = "\n    @".join(rec.data.get("decorators", [])).strip()
            if decorators:
                decorators = f"    @{decorators}\n"
            code = rec.data.get("code", "")
            rec.code = f"{decorators}{code}"

    def _to_dict(self, code=False):
        self.ensure_one()
        data = {
            "name": self.name,
            "signature": self.signature,
        }
        if code:
            data["code"] = self.code
        return data
