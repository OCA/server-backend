# Copyright 2021 Open Source Integrators
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).


from odoo import Command
from odoo.exceptions import ValidationError

from .test_role_common import TestUserRoleCommon


class TestUserRoleCompany(TestUserRoleCommon):
    def test_ir_model_access_immutable_groups(self):
        """Self-writable & admin group survives re-computation from roles"""
        # A group sets from the settings is kept
        self.test_user.group_ids |= self.env.ref("base.group_multi_company")
        browsing_user = self.browsing_user.with_context(
            allowed_company_ids=self.company2.ids
        )
        self.assertTrue(browsing_user.has_group("base.group_multi_company"))

        # Preserve last admin
        admin_user = self.env.ref("base.user_admin").user_ids
        admin_user.role_line_ids = [Command.create({"role_id": self.role_user.id})]
        self.assertTrue(admin_user.has_group("base.group_system"))

    def test_groups_asked_by_another_user(self):
        """
        This verifies the condition in `_get_role_companies`.
        When somebody else reads the groups of the user's main company, this does
        not change the user's permissions.
        """
        # Just browse 'test_user' by another user
        system_user = self.env.ref("base.user_root")
        test_user_browsed = self.test_user.with_user(system_user).with_context(
            allowed_company_ids=self.company2.ids
        )
        # And verify common data setup
        self.assertTrue(test_user_browsed.has_group("base.group_erp_manager"))
        self.assertFalse(self._check_access(browsing_companies=self.company2))

    def test_ir_model_access_is_company_aware_single(self):
        # User browsing on company2
        self.assertIn(self.group_settings, self.test_user.group_ids)
        self.assertFalse(
            self._check_access(browsing_companies=self.company2),
            "On company2, the user is only a user, even if 'base.group_erp_manager' "
            "is written in 'user.group_ids'. Indeed, 'all_group_ids' is computed on-"
            "the-fly and is role-company-aware.",
        )

        # User browsing on company1
        self.assertTrue(
            self._check_access(browsing_companies=self.company1),
            "The access is granted to `ir.model.access`, not because "
            "'base.group_erp_manager' is written in 'user.group_ids' but because "
            "'all_group_ids' compute it and has it on-the-fly.",
        )

    def test_ir_model_access_is_company_aware_multiple(self):
        both_companies = self.company1 | self.company2

        # User browsing on both companies
        self.assertFalse(
            self._check_access(browsing_companies=both_companies),
            "The user still does not have 'base.group_erp_manager' on company2, "
            "like in previous test (browsing a single company at once).",
        )

        # Let's allow the role on both companies
        self.test_user.role_line_ids.company_ids = both_companies
        self.assertTrue(
            self._check_access(browsing_companies=both_companies),
            "The 'base.group_erp_manager' is now enabled for the user on company2, "
            "so it should read 'ir.model.access' on both companies.",
        )

    def test_ir_rule_is_company_aware(self):
        """
        In addons/base/models/ir_rule.py, the `_compute_domain` is already company-aware
        since v19.0:
        - 'allowed_company_ids' listed in @api.ormcache
        - 'all_group_ids' used in code
        ==> Just ensure `ir.rule` are well aware of company-dependant roles
        like 'ir.model.access'"""
        # Test dataset
        Category = self.env["res.partner.category"]
        visible_with_role, _ = Category.create(
            [
                {"name": "Visible with role"},
                {"name": "Other category"},
            ]
        )
        self.env["ir.rule"].create(
            {
                "name": "Only see one category with group_settings",
                "model_id": self.env["ir.model"]._get("res.partner.category").id,
                "groups": [Command.set([self.group_settings.id])],
                "domain_force": f"[('id', '=', {visible_with_role.id})]",
            }
        )

        categories_on_company1 = (
            Category.with_user(self.test_user)
            .with_context(allowed_company_ids=self.company1.ids)
            .search([])
        )
        self.assertEqual(
            categories_on_company1,
            visible_with_role,
            "The ir.rule should restrict visibility to the first category.",
        )

        categories_on_company2 = (
            Category.with_user(self.test_user)
            .with_context(allowed_company_ids=self.company2.ids)
            .search([])
        )
        self.assertEqual(
            categories_on_company2,
            Category.search([]),
            "The role's group is NOT active on company2, so its ir.rule "
            "must not apply there: every category should be visible.",
        )

    def test_check_company_constrain(self):
        """Ensure the companies of a role line are in the range of user's companies"""
        user_vals = {
            "name": "ROLES TEST USER 2",
            "login": "test_user_2",
            "company_ids": self.company1.ids,
            "role_line_ids": [
                Command.create(
                    {
                        "role_id": self.role_settings.id,
                        "company_ids": self.company2.ids,
                    }
                ),
            ],
        }
        with self.assertRaises(ValidationError):
            self.env["res.users"].create(user_vals)
