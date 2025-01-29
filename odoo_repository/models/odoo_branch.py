# Copyright 2023 Camptocamp SA
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from odoo import api, fields, models


class OdooBranch(models.Model):
    _name = "odoo.branch"
    _description = "Odoo Branch"
    _order = "sequence, name"

    name = fields.Char(required=True, index=True)
    odoo_version_id = fields.Many2one(
        comodel_name="odoo.branch",
        ondelete="restrict",
        string="Odoo Version",
        domain=[("is_odoo_version", "=", True)],
        help=(
            "Field to set if the branch doesn't represent an Odoo version, "
            "like `master` or `main`."
        ),
    )
    is_odoo_version = fields.Boolean(compute="_compute_is_odoo_version", store=True, readonly=True)
    odoo_version = fields.Char(compute="_compute_odoo_version", store=True, readonly=True)
    active = fields.Boolean(default=True)
    repository_branch_ids = fields.One2many(
        comodel_name="odoo.repository.branch",
        inverse_name="branch_id",
        string="Repositories",
        readonly=True,
    )
    sequence = fields.Integer()

    _sql_constraints = [
        ("name_odoo_version_id_uniq", "UNIQUE (name, odoo_version_id)", "This branch already exists."),
    ]

    def init(self):
        # Index to complete unique constraint 'name_odoo_version_id_uniq'.
        # This is mandatory to support odoo_version_id=NULL in the constraint,
        # so we cannot create the same branch twice.
        indexes = [
            # PostgreSQL < 15 (partial indexes)
            """
                CREATE UNIQUE INDEX IF NOT EXISTS odoo_branch_uniq_not_null
                ON odoo_branch (name, odoo_version_id)
                WHERE odoo_version_id IS NOT NULL;
            """,
            """
                CREATE UNIQUE INDEX IF NOT EXISTS odoo_branch_uniq_null
                ON odoo_branch (name, odoo_version_id)
                WHERE odoo_version_id IS NULL;
            """
            # PostgreSQL >= 15 (with NULLS NOT DISTINCT)
            # """
            #     CREATE UNIQUE INDEX odoo_branch_uniq
            #     ON odoo_branch (name, odoo_version_id)
            #     NULLS NOT DISTINCT;
            # """
        ]
        for index in indexes:
            self._cr.execute(index)

    @api.depends("odoo_version_id")
    def _compute_is_odoo_version(self):
        for rec in self:
            rec.is_odoo_version = not rec.odoo_version_id

    @api.depends("name", "odoo_version_id", "is_odoo_version")
    def _compute_odoo_version(self):
        for rec in self:
            rec.odoo_version = rec.name
            if rec.odoo_version_id:
                rec.odoo_version = rec.odoo_version_id.name

    @api.model
    def _recompute_sequence(self):
        """Recompute the 'sequence' field to get release branches sorted."""
        self.flush_recordset()
        odoo_versions_to_recompute = self._get_all_odoo_versions()
        for odoo_version in odoo_versions_to_recompute:
            query = """
                UPDATE odoo_branch
                SET sequence = (
                    SELECT pos.position
                    FROM (
                        SELECT
                            id,
                            row_number() OVER (
                                ORDER BY string_to_array(name, '.')::int[]
                            ) AS position
                        FROM odoo_branch
                        WHERE odoo_version = true
                    ) as pos
                    WHERE pos.id = %(id)s
                )
                WHERE id = %(id)s;
            """
            args = {
                "id": odoo_version.id,
            }
            self.env.cr.execute(query, args)
        self.invalidate_recordset(["sequence"])

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        res._recompute_sequence()
        return res

    def write(self, values):
        res = super().write(values)
        self._recompute_sequence()
        return res

    def action_scan(self, force=False):
        """Scan this branch in all repositories."""
        self.repository_branch_ids.action_scan(force=force)

    def action_force_scan(self):
        """Force the scan of this branch in all repositories.

        It will restart the scan without considering the last scanned commit,
        overriding already collected module data if any.
        """
        return self.action_scan(force=True)

    @api.model
    def _get_all_odoo_versions(self):
        """Return all Odoo versions, even archived ones."""
        return self.with_context(active_test=False).search(
            [("odoo_version", "=", True)]
        )
