import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    recompute_odoo_branch(env)
    recompute_odoo_repository_branch(env)
    recompute_odoo_module_branch(env)


def recompute_odoo_branch(env):
    _logger.info("Recompute '<odoo.branch> fields...")
    recs = env["odoo.branch"].with_context(active_test=False).search([])
    recs.modified(["name", "odoo_version_id"])
    recs.flush_recordset(list(recs._fields))


def recompute_odoo_repository_branch(env):
    _logger.info("Recompute '<odoo.repository.branch> fields...")
    recs = env["odoo.repository.branch"].with_context(active_test=False).search([])
    recs.modified(["branch_id"])
    recs.flush_recordset(list(recs._fields))


def recompute_odoo_module_branch(env):
    _logger.info("Recompute '<odoo.module.branch> fields...")
    recs = env["odoo.module.branch"].with_context(active_test=False).search(
        [("repository_branch_id.branch_id.is_odoo_version", "=", False)]
    )
    recs.modified(["branch_id"])
    recs.flush_recordset(list(recs._fields))
