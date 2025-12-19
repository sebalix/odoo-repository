# Copyright 2025 Sebastien Alix <https://github.com/sebalix>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models


class OdooModuleBranch(models.Model):
    _inherit = "odoo.module.branch"

    model_ids = fields.One2many(
        comodel_name="odoo.module.branch.model",
        inverse_name="module_branch_id",
        string="Models",
    )
    models_count = fields.Integer(compute="_compute_models_count")

    @api.depends("model_ids")
    def _compute_models_count(self):
        for rec in self:
            rec.models_count = len(self.model_ids)

    def open_models(self):
        self.ensure_one()
        xml_id = "odoo_repository_code.odoo_module_branch_model_action"
        action = self.env["ir.actions.actions"]._for_xml_id(xml_id)
        action["name"] = _("Models")
        action["domain"] = [("id", "in", self.model_ids.ids)]
        action["context"] = {}
        return action

    def push_scanned_data(self, repo_branch_id, module, data):
        module_branch = super().push_scanned_data(repo_branch_id, module, data)
        module_branch._import_code(data)
        return module_branch

    def _import_code(self, data):
        self.ensure_one()
        # Import Odoo data models
        if data.get("models"):
            self._import_code_odoo_models(data["models"])

    def _import_code_odoo_models(self, data_models):
        self.ensure_one()
        # These are entries created/updated from scanned module
        mb_model_ids = []
        mb_model_field_ids = []
        mb_model_method_ids = []
        for model_name, data in data_models.items():
            odoo_model = self._get_or_create_odoo_model(model_name, data)
            odoo_model_version = self._get_or_create_odoo_model_version(odoo_model)
            vals = self._prepare_odoo_module_branch_model_values(
                odoo_model_version, data
            )
            mb_model = self._create_or_update_odoo_module_branch_model(vals)
            mb_model_ids.append(mb_model.id)
            # Import fields
            for field_data in data.get("fields", {}).values():
                vals = self._prepare_odoo_module_branch_model_field_values(
                    mb_model, field_data
                )
                field_ = self._create_or_update_odoo_module_branch_model_field(vals)
                mb_model_field_ids.append(field_.id)
            # Import methods
            for method_data in data.get("methods", {}).values():
                vals = self._prepare_odoo_module_branch_model_method_values(
                    mb_model, method_data
                )
                method = self._create_or_update_odoo_module_branch_model_method(vals)
                mb_model_method_ids.append(method.id)
        # TODO: remove outdated data models / fields / methods from scanned module

    def _prepare_odoo_module_branch_model_values(self, odoo_model_version, data):
        self.ensure_one()
        # Handle custom types
        model_type = data["type"]
        available_types = [
            elt[0]
            for elt in self.env["odoo.module.branch.model"]
            ._fields["model_type"]
            .selection
        ]
        if model_type not in available_types:
            model_type = "Other"
        return {
            "module_branch_id": self.id,
            "odoo_model_version_id": odoo_model_version.id,
            "inherit": data.get("inherit", False),
            "data": data,
            "model_type": model_type,
        }

    def _create_or_update_odoo_module_branch_model(self, vals):
        self.ensure_one()
        rec = self.env["odoo.module.branch.model"].search(
            [
                ("module_branch_id", "=", vals["module_branch_id"]),
                ("odoo_model_version_id", "=", vals["odoo_model_version_id"]),
            ]
        )
        if rec:
            rec.sudo().write(vals)
        else:
            rec = self.env["odoo.module.branch.model"].sudo().create(vals)
        return rec

    def _get_or_create_odoo_model(self, model_name, data):
        self.ensure_one()
        rec = self.env["odoo.model"].search([("name", "=", model_name)], limit=1)
        if not rec:
            vals = {"name": model_name}
            rec = self.env["odoo.model"].sudo().create(vals)
        return rec

    def _get_or_create_odoo_model_version(self, odoo_model):
        self.ensure_one()
        rec = self.env["odoo.model.version"].search(
            [
                ("odoo_model_id", "=", odoo_model.id),
                ("odoo_version_id", "=", self.branch_id.id),
            ],
            limit=1,
        )
        if not rec:
            vals = {
                "odoo_model_id": odoo_model.id,
                "odoo_version_id": self.branch_id.id,
            }
            rec = self.env["odoo.model.version"].sudo().create(vals)
        return rec

    # == fields import ==

    def _prepare_odoo_module_branch_model_field_values(self, module_branch_model, data):
        self.ensure_one()
        return {
            "module_branch_model_id": module_branch_model.id,
            "name": data["name"],
            "data": data,
            "field_type": data["type"],
        }

    def _create_or_update_odoo_module_branch_model_field(self, vals):
        self.ensure_one()
        model_ = self.env["odoo.module.branch.model.field"]
        rec = model_.search(
            [
                ("module_branch_model_id", "=", vals["module_branch_model_id"]),
                ("name", "=", vals["name"]),
            ],
            limit=1,
        )
        if rec:
            rec.sudo().write(vals)
        else:
            rec = model_.sudo().create(vals)
        return rec

    # == methods import ==

    def _prepare_odoo_module_branch_model_method_values(
        self, module_branch_model, data
    ):
        self.ensure_one()
        return {
            "module_branch_model_id": module_branch_model.id,
            "name": data["name"],
            "data": data,
        }

    def _create_or_update_odoo_module_branch_model_method(self, vals):
        self.ensure_one()
        model_ = self.env["odoo.module.branch.model.method"]
        rec = model_.search(
            [
                ("module_branch_model_id", "=", vals["module_branch_model_id"]),
                ("name", "=", vals["name"]),
            ],
            limit=1,
        )
        if rec:
            rec.sudo().write(vals)
        else:
            rec = model_.sudo().create(vals)
        return rec

    def _to_dict(self):
        data = super()._to_dict()
        data["models"] = [model._to_dict() for model in self.model_ids]
        return data
