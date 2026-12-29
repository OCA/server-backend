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
        "company_id",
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
        """
        Override:
        - compute users groups on-the-fly, implied by company-aware roles
        - and keep features of `base_user_role` (self-writable groups & last admin)
        """
        user_with_roles = self.filtered("role_line_ids")
        res = super(ResUsers, self - user_with_roles)._compute_all_group_ids()

        self_writable = self._get_self_writable_groups()
        admin_group = self.env.ref("base.group_system")
        for user in user_with_roles:
            companies = user._get_role_companies()
            roles = user._get_company_aware_roles(companies).role_id
            kept = user.group_ids & self_writable
            # No role gives admin, but user had it: keept it
            enabled_roles = user.role_line_ids.filtered("is_enabled").role_id
            if (
                admin_group in user.group_ids
                and admin_group not in enabled_roles.all_implied_ids
            ):
                kept |= admin_group
            user.all_group_ids = roles.all_implied_ids | kept.all_implied_ids
        return res

    @tools.ormcache("self.id", "tuple(self._get_role_companies().ids)")
    def _get_group_ids(self):
        """ORM override WITHOUT calling super(), else it returns parent cache
        We add 'self._get_role_companies().ids' in @tools.ormcache.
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
             => Follow logic of `odoo/orm/environments.py::company()`
        """
        self.ensure_one()

        # Security: `self` is the browsing user => always returns its own companies.
        # Used by methods `has_group()` and `check()`.
        if self == self.env.user:
            return self.env.companies

        # Someone (`self.env.user`) is browsing another user (`self`).
        # Do **NOT** return:
        # - `self.env.companies`: this would mix caller's context with the cache key of
        #   `_get_group_ids` of another user
        # - `self.company_ids`: the intersection could store a wrong `res.users.share`,
        #   thus blocking the access to backend for the user. We have more chance of
        #   having it right with `company_id`.
        return self.company_id
