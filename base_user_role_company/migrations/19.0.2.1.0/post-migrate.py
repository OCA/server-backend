# Copyright (C) 2026 Akretion
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


def _merge_role_lines(env):
    """
    Following migration of `company_id` -> `company_ids`,
    merge the lines of the same (user_id, role_id, date_from, date_to)
    """
    lines = (
        env["res.users.role.line"]
        .with_context(active_test=False)
        .search([], order="id")
    )
    groups = lines.grouped(
        lambda line: (line.user_id, line.role_id, line.date_from, line.date_to)
    )
    for group in groups.values():
        kept_line, merged_lines = group[0], group[1:]
        if all(line.company_ids for line in group):
            # drop roles lines for companies the user no longer has
            companies = group.company_ids & group.user_id.company_ids
            if not companies:  # the role applies nowhere anymore
                group.unlink()
                continue
        else:
            companies = env["res.company"]  # global

        _logger.info("Merge role lines %s into %s", merged_lines.ids, kept_line.id)
        merged_lines.unlink()
        if kept_line.company_ids != companies:
            kept_line.company_ids = companies


@openupgrade.migrate()
def migrate(env, version):
    # Fill the new `company_ids` (Many2many) relation table from the values
    # `pre-migrate.py` preserved under `company_id_old`, then drop it.
    openupgrade.m2o_to_x2m(
        env.cr,
        env["res.users.role.line"],
        "res_users_role_line",
        "company_ids",
        "company_id_old",
    )
    openupgrade.drop_columns(env.cr, [("res_users_role_line", "company_id_old")])

    _merge_role_lines(env)
