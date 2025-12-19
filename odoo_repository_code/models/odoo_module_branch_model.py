# Copyright 2025 Sebastien Alix <https://github.com/sebalix>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.tools.safe_eval import safe_eval


class OdooModuleBranchModel(models.Model):
    _name = "odoo.module.branch.model"
    _description = "Odoo model found in a scanned module"
    _order = (
        "repository_sequence, odoo_model_name, "
        "odoo_version_sequence DESC, global_dependency_level, module_name"
    )

    module_branch_id = fields.Many2one(
        comodel_name="odoo.module.branch",
        ondelete="cascade",
        string="Module",
    )
    module_id = fields.Many2one(
        related="module_branch_id.module_id", store=True, index=True
    )
    module_name = fields.Char(
        related="module_branch_id.module_name", store=True, index=True
    )
    odoo_model_version_id = fields.Many2one(
        comodel_name="odoo.model.version",
        ondelete="restrict",
        string="Model (for this Odoo version)",
        required=True,
        index=True,
    )
    odoo_model_id = fields.Many2one(
        related="odoo_model_version_id.odoo_model_id",
        string="Model",
        store=True,
        index=True,
    )
    odoo_model_name = fields.Char(
        related="odoo_model_version_id.odoo_model_id.name",
        string="Model name",
        store=True,
        index=True,
    )
    odoo_version_id = fields.Many2one(
        related="module_branch_id.branch_id", store=True, index=True
    )
    odoo_version_sequence = fields.Integer(
        related="module_branch_id.branch_id.sequence",
        store=True,
        string="Odoo Version Sequence",
    )
    org_id = fields.Many2one(related="module_branch_id.org_id", store=True, index=True)
    repository_id = fields.Many2one(
        related="module_branch_id.repository_id", store=True, index=True
    )
    repository_sequence = fields.Integer(
        related="module_branch_id.repository_id.sequence",
        store=True,
        string="Repository Sequence",
    )
    global_dependency_level = fields.Integer(
        related="module_branch_id.global_dependency_level", store=True
    )
    name = fields.Char(compute="_compute_name", store=True)
    active = fields.Boolean(default=True)
    data = fields.Serialized()
    inherit = fields.Char(compute="_compute_fields", store=True, index=True)
    inherits = fields.Char(compute="_compute_fields", store=True, index=True)
    model_type = fields.Selection(
        selection=[
            ("AbstractModel", "AbstractModel"),
            ("Model", "Model"),
            ("TransientModel", "TransientModel"),
            ("Other", "Other"),
        ],
        string="Type",
        default="Model",
        required=True,
        index=True,
    )
    order = fields.Char()
    field_ids = fields.One2many(
        comodel_name="odoo.module.branch.model.field",
        inverse_name="module_branch_model_id",
        string="Fields",
    )
    method_ids = fields.One2many(
        comodel_name="odoo.module.branch.model.method",
        inverse_name="module_branch_model_id",
        string="Methods",
    )
    root_id = fields.Many2one(
        string="Origin",
        comodel_name="odoo.module.branch.model",
        compute="_compute_root_id",
        recursive=True,
    )
    root_warning = fields.Html(compute="_compute_root_id")
    inherit_ids = fields.Many2many(
        comodel_name="odoo.model.version",
        compute="_compute_inherit_ids",
    )
    inherits_ids = fields.Many2many(
        comodel_name="odoo.model.version",
        compute="_compute_inherits_ids",
    )

    @api.depends("odoo_model_id", "module_branch_id")
    def _compute_name(self):
        for rec in self:
            rec.name = (
                f"{rec.odoo_model_id.name} in {rec.module_branch_id.display_name}"
            )

    @api.depends("data")
    def _compute_fields(self):
        for rec in self:
            inherits = rec.data.get("inherits", {})
            rec.inherits = str(inherits) if inherits else False
            inherit = rec.data.get("inherit", False)
            rec.inherit = str(inherit) if inherit else False

    @api.depends("data")
    def _compute_inherit_ids(self):
        for rec in self:
            rec.inherit_ids = False
            inherit = safe_eval(repr(rec.data.get("inherit")))
            if isinstance(inherit, str):
                inherit = [inherit]
            if inherit:
                models = self.env["odoo.model.version"].search(
                    [
                        ("odoo_model_id", "in", inherit),
                        ("odoo_version_id", "=", rec.odoo_version_id.id),
                    ]
                )
                rec.inherit_ids = models

    @api.depends("data")
    def _compute_inherits_ids(self):
        for rec in self:
            rec.inherits_ids = False
            inherits = safe_eval(repr(rec.data.get("inherits")))
            if inherits:
                models = self.env["odoo.model.version"].search(
                    [
                        ("odoo_model_id", "in", list(inherits)),
                        ("odoo_version_id", "=", rec.odoo_version_id.id),
                    ]
                )
                rec.inherits_ids = models

    @api.depends("odoo_model_version_id")
    def _compute_root_id(self):
        for rec in self:
            root = rec.search(
                [("odoo_model_version_id", "=", rec.odoo_model_version_id.id)],
                order="global_dependency_level",
                limit=1,
            )
            rec.root_id = root if root != rec else False
            # Warning if the root module is not found in known dependencies
            rec.root_warning = False
            deps = rec.module_branch_id._get_recursive_dependencies()
            if (
                rec.root_id
                and root.module_branch_id not in deps
                # All modules are depending on base even if not listed,
                # no need to display a warning in such case
                and rec.root_id.module_name != "base"
            ):
                rec.root_warning = _(
                    Markup(
                        "<b>{root}</b> is not in the known dependencies of <b>{module}</b>."
                    )
                ).format(root=rec.root_id.module_name, module=rec.module_name)

    def _to_dict(self):
        self.ensure_one()
        return {
            "name": self.odoo_model_name,
            "inherit": self.inherit,
            "inherits": self.inherits,
            "type": self.model_type,
            "order": self.order,
            "fields": [rec._to_dict() for rec in self.field_ids],
            "methods": [rec._to_dict() for rec in self.method_ids],
        }
