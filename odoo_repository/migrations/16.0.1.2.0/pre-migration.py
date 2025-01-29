import logging

from odoo import SUPERUSER_ID, api, tools

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    # res = migrate_odoo_branch(cr)
    migrate_odoo_repository_clone_branch_id(cr)


def migrate_odoo_branch(cr):
    _logger.info("Migrate '<odoo.repository>.clone_branch_id' as <odoo.branch>...")
    # Rename <odoo.branch>.odoo_version to is_odoo_version
    query = "ALTER TABLE odoo_branch RENAME COLUMN odoo_version TO is_odoo_version;"
    cr.execute(query)
    # Pre-create <odoo.branch>.odoo_version_id column
    tools.sql.create_column(cr, "odoo_branch", "odoo_version_id", "integer")
    # Drop constraint on 'odoo_branch'
    cr.execute("ALTER TABLE odoo_branch DROP CONSTRAINT odoo_branch_name_uniq;")
    # Get repositories
    query = """
        SELECT id, clone_branch_id, odoo_version_id
        FROM odoo_repository
        WHERE clone_branch_id IS NOT NULL;
    """
    cr.execute(query)
    repositories = cr.dictfetchall()
    # Gather Odoo branches (versions) per specific branche names
    data = {}   # {'master'.id: ['14.0'.id, '16.0'.id], '18.0-mig'.id: ['18.0'.id]}
    for repo in repositories:
        specific_branch_id = repo["clone_branch_id"]
        odoo_version_id = repo["odoo_version_id"]
        if specific_branch_id not in data:
            data[specific_branch_id] = []
        if odoo_version_id not in data[specific_branch_id]:
            data[specific_branch_id].append(odoo_version_id)
    # Create specific <odoo.branch> records
    res = {}
    for specific_branch_id, odoo_version_ids in data.items():
        query = "SELECT name FROM odoo_branch WHERE id=%s;"
        args = (specific_branch_id,)
        cr.execute(query, args)
        specific_branch = cr.dictfetchone()
        for odoo_version_id in odoo_version_ids:
            insert = """
                INSERT INTO odoo_branch
                (create_date, create_uid, name, odoo_version_id, is_odoo_version, active)
                VALUES
                (now(), 1, %s, %s, false, true)
                RETURNING id;
            """
            args = (specific_branch["name"], odoo_version_id)
            cr.execute(insert, args)
            row = cr.dictfetchone()
            res[(odoo_version_id, specific_branch["name"])] = row["id"]
    return res


def migrate_odoo_repository_clone_branch_id(cr):
    _logger.info("Migrate '<odoo.repository>.clone_branch_id' as <odoo.repository.branch>...")
    # Rename <odoo.branch>.odoo_version to is_odoo_version
    query = "ALTER TABLE odoo_branch RENAME COLUMN odoo_version TO is_odoo_version;"
    cr.execute(query)
    # Pre-create <odoo.branch>.odoo_version_id column
    tools.sql.create_column(cr, "odoo_branch", "odoo_version_id", "integer")
    # Change the constraint on 'odoo_branch'
    cr.execute("ALTER TABLE odoo_branch DROP CONSTRAINT odoo_branch_name_uniq;")
    cr.execute(
        "ALTER TABLE odoo_branch "
        "ADD CONSTRAINT odoo_branch_name_odoo_version_id_uniq "
        "UNIQUE (name, odoo_version_id);"
    )
    # Pre-create <odoo.repository.branch>.odoo_version_id column
    tools.sql.create_column(cr, "odoo_repository_branch", "odoo_version_id", "integer")
    # <odoo.repository>.clone_branch_id is converted to a <odoo.repository.branch>
    # Get repositories
    query = """
        SELECT id, name, clone_branch_id, odoo_version_id
        FROM odoo_repository
        WHERE clone_branch_id IS NOT NULL;
    """
    cr.execute(query)
    repositories = cr.dictfetchall()
    for repo in repositories:
        # Create if not exists the <odoo.branch> record corresponding to
        # the specific branch in a given Odoo version
        query = "SELECT name FROM odoo_branch WHERE id=%s;"
        args = (repo["clone_branch_id"],)
        cr.execute(query, args)
        specific_branch = cr.dictfetchone()
        insert = """
            INSERT INTO odoo_branch
            (create_date, create_uid, name, odoo_version_id, is_odoo_version, active)
            VALUES
            (now(), 1, %s, %s, false, true)
            ON CONFLICT (name, odoo_version_id) DO UPDATE
                SET name = EXCLUDED.name
            RETURNING id;
        """
        args = (specific_branch["name"], repo["odoo_version_id"])
        cr.execute(insert, args)
        row = cr.dictfetchone()
        new_branch_id = row["id"]
        # Update <odoo.module.branch> records to target this dedicated branch
        # query = """
        #     UPDATE odoo_module_branch
        #     SET branch_id = %s
        #     WHERE repository_id = %s AND branch_id = %s;
        # """
        # args = (new_branch_id, repo["id"], repo["odoo_version_id"])
        # cr.execute(query, args)
        # Update existing <odoo.repository.branch> records
        query = """
            SELECT orb.id, branch_id, ob.is_odoo_version
            FROM odoo_repository_branch orb
            LEFT JOIN odoo_branch ob ON orb.branch_id = ob.id
            WHERE repository_id = %s;
        """
        args = (repo["id"],)
        cr.execute(query, args)
        repo_branches = cr.dictfetchall()
        for repo_branch in repo_branches:
            if not repo_branch["is_odoo_version"]:
                __import__("pdb").set_trace()
                continue
            query = """
                UPDATE odoo_repository_branch
                SET branch_id=%s, odoo_version_id=%s
                WHERE id=%s
            """
            args = (new_branch_id, repo["odoo_version_id"], repo_branch["id"])
            cr.execute(query, args)
        # Create missing <odoo.repository.branch> records
        query = """
            SELECT id
            FROM odoo_repository_branch
            WHERE repository_id=%s AND branch_id=%s;
        """
        args = (repo["id"], new_branch_id)
        cr.execute(query, args)
        repo_branch = cr.dictfetchone()
        if repo_branch:
            continue
        insert = """
            INSERT INTO odoo_repository_branch
            (
                create_date, create_uid, write_date, write_uid,
                repository_id, branch_id, odoo_version_id
            )
            VALUES
            (now(), 1, now(), 1, %s, %s, %s);
        """
        args = (repo["id"], new_branch_id, repo["odoo_version_id"])
        cr.execute(insert, args)
    # Clean up old specific branches
    query = """
        SELECT DISTINCT(clone_branch_id)
        FROM odoo_repository
        WHERE clone_branch_id IS NOT NULL;
    """
    cr.execute(query)
    old_branch_ids = tuple([row["clone_branch_id"] for row in cr.dictfetchall()])
    if old_branch_ids:
        cr.execute("UPDATE odoo_repository SET clone_branch_id = NULL;")
        cr.execute("DELETE FROM odoo_branch WHERE id IN %s;", (old_branch_ids,))
