# Copyright (C) 2021 Open Source Integrators
# Copyright (C) 2026 Akretion
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, models, tools


class ResUsers(models.Model):
    _inherit = "res.users"

    # -------------------------------------------------
    # Override from `base_user_role`
    # -------------------------------------------------
    def _get_enabled_roles(self):
        """
        Write `res.users::group_ids` with the groups of user's default `company_id`.
        This is NOT used for access right/rule check but only for presentation in user's
        form
        """
        res = super()._get_enabled_roles()
        return res.filtered(
            lambda role_line: not role_line.company_ids
            or self.company_id in role_line.company_ids
        )

    def set_groups_from_roles(self, force=False):
        """
        A) This handle the case when an administrator writes `company_ids` of a browsing
           user => we clear all cache so the rights of the browsing user are updated
           immediatly.
        B) Other cases of cache invalidation are handled by `@tools.ormcache`
        """
        res = super().set_groups_from_roles(force)

        if force or self.role_line_ids:
            self.env.registry.clear_cache()

        return res

    # -------------------------------------------------
    # Override ORM
    # -------------------------------------------------
    @api.depends(
        # companies
        "company_ids",
        "role_line_ids.company_ids",
        # groups
        "role_line_ids.role_id",
        "group_ids.all_implied_ids",
        # dates implies 'is_enabled'
        "role_line_ids.date_from",
        "role_line_ids.date_to",
    )
    @api.depends_context("allowed_company_ids", "uid")
    def _compute_all_group_ids(self):
        """Override: compute users groups implied by company-aware roles"""
        user_with_roles = self.filtered("role_line_ids")
        res = super(ResUsers, self - user_with_roles)._compute_all_group_ids()

        # Do like in super():
        # - avoid dropping user's own `group_ids`
        # - preserve the last admin
        immutable = self._get_self_writable_groups() | self.env.ref("base.group_system")
        for user in user_with_roles:
            companies = user._get_role_companies()
            roles = user._get_company_aware_roles(companies).role_id
            user.all_group_ids = (
                roles.all_implied_ids | (user.group_ids & immutable).all_implied_ids
            )
        return res

    @tools.ormcache("self.id", "tuple(self.env.companies.ids)")
    def _get_group_ids(self):
        """ORM override WITHOUT calling super(), else it returns parent cache
        We add 'self.env.companies.ids' in @tools.ormcache.
        To keep synched with: addons/base/models/res_users::_get_group_ids"""
        self.ensure_one()
        return self.all_group_ids._ids

    # -------------------------------------------------
    # Logics
    # -------------------------------------------------
    def _get_company_aware_roles(self, companies):
        """Return the roles company-aware. If several companies are active, only return
        the INTERSECTION of the roles possible in these companies. This prevents
        extending a role initially given in a Company A to a company B when a user
        is browsing with the 2 companies active.
        """
        if not self.role_line_ids:
            return self.env["res.users.role.line"]

        enabled_role_lines = self.role_line_ids.filtered("is_enabled")
        company_roles_lines = enabled_role_lines.filtered("company_ids")
        global_roles_lines = enabled_role_lines - company_roles_lines
        company_roles_lines_intersect = company_roles_lines.browse()
        for role_lines in company_roles_lines.grouped("role_id").values():
            # if the role is enabled in all companies
            if set(companies.ids) <= set(role_lines.company_ids.ids):
                company_roles_lines_intersect |= role_lines

        return global_roles_lines | company_roles_lines_intersect

    def _get_role_companies(self):
        """
        Return the company(ies) to consider for computation of users' groups from roles.
        2 use-cases:
        (1) `self` is the browsing user.
             Use-case: security methods `.has_group()` or `.check()`.
             => `self.env.companies` makes sens, return it
        (2)  A browsing user (`self.env.user`) is fetching the groups of another user
             (`self`), so `self.env.companies` is not relevant.
             Use-case: API call
             => Follow logic of `odoo/orm/environments.py:company()`
        """
        self.ensure_one()
        if self == self.env.user:  # (1)
            return self.env.companies
        return self.company_id  # (2)
