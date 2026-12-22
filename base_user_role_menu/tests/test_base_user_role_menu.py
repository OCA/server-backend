# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, new_test_user


class TestBaseUserRoleMenu(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.group_a = cls.env["res.groups"].create({"name": "Test Group A"})
        cls.group_b = cls.env["res.groups"].create({"name": "Test Group B"})

        cls.group_parent = cls.env["res.groups"].create(
            {
                "name": "Test Group Parent",
            }
        )

        cls.role_a = cls.env["res.users.role"].create({"name": "Role A"})
        cls.role_b = cls.env["res.users.role"].create({"name": "Role B"})
        cls.role_parent = cls.env["res.users.role"].create({"name": "Role Parent"})

        cls.role_a.write({"implied_ids": [Command.link(cls.group_a.id)]})
        cls.role_b.write({"implied_ids": [Command.link(cls.group_b.id)]})
        cls.role_parent.write({"implied_ids": [Command.link(cls.role_a.group_id.id)]})

        cls.menu_a = cls.env["ir.ui.menu"].create(
            {
                "name": "Test Menu A",
                "groups_id": [Command.link(cls.role_a.group_id.id)],
            }
        )
        cls.menu_b = cls.env["ir.ui.menu"].create(
            {
                "name": "Test Menu B",
                "groups_id": [Command.link(cls.role_b.group_id.id)],
            }
        )
        cls.menu_both = cls.env["ir.ui.menu"].create(
            {
                "name": "Test Menu Both",
                "groups_id": [
                    Command.link(cls.role_a.group_id.id),
                    Command.link(cls.role_b.group_id.id),
                ],
            }
        )
        cls.menu_free = cls.env["ir.ui.menu"].create({"name": "Test Menu Free"})
        cls.group_orphan = cls.env["res.groups"].create({"name": "Test Group Orphan"})
        cls.menu_orphan = cls.env["ir.ui.menu"].create(
            {
                "name": "Test Menu Orphan",
                "groups_id": [Command.link(cls.group_orphan.id)],
            }
        )
        cls.role_manager = new_test_user(
            cls.env, login="role_manager", groups="base.group_erp_manager"
        )
        cls.menu_model = (
            cls.env["ir.ui.menu"]
            .with_user(cls.role_manager)
            .with_context(**{"ir.ui.menu.full_list": True})
        )

    def test_menu_with_single_group_returns_matching_role(self):
        self.assertIn(self.role_a, self.menu_a.role_ids)
        self.assertNotIn(self.role_b, self.menu_a.role_ids)

    def test_menu_with_two_groups_returns_both_roles(self):
        self.assertIn(self.role_a, self.menu_both.role_ids)
        self.assertIn(self.role_b, self.menu_both.role_ids)

    def test_menu_without_groups_has_no_role(self):
        self.assertTrue(self.menu_free.has_no_role)
        self.assertFalse(self.menu_free.role_ids)

    def test_implied_group_propagates_role(self):
        self.menu_a._compute_role_ids()
        self.assertIn(self.role_parent, self.menu_a.role_ids)

    def test_menu_with_unreachable_group_has_no_role(self):
        self.assertTrue(self.menu_orphan.has_no_role)
        self.assertFalse(self.menu_orphan.role_ids)

    def test_role_menu_ids(self):
        role_a = self.role_a.with_user(self.role_manager)
        self.assertEqual(role_a.menu_ids, self.menu_a | self.menu_both)
        self.assertEqual(role_a.menu_count, 2)

    def test_search_role_ids(self):
        menus = self.menu_model.search([("role_ids", "in", self.role_b.ids)])
        self.assertIn(self.menu_b, menus)
        self.assertIn(self.menu_both, menus)
        self.assertNotIn(self.menu_a, menus)

    def test_search_role_ids_false(self):
        menus = self.menu_model.search([("role_ids", "=", False)])
        self.assertIn(self.menu_free, menus)
        self.assertIn(self.menu_orphan, menus)
        self.assertNotIn(self.menu_a, menus)

    def test_search_role_ids_unsupported_operator(self):
        with self.assertRaises(UserError):
            self.menu_model.search([("role_ids", "ilike", "Role")])

    def test_search_has_no_role(self):
        menus = self.menu_model.search([("has_no_role", "=", True)])
        self.assertIn(self.menu_free, menus)
        self.assertIn(self.menu_orphan, menus)
        self.assertNotIn(self.menu_a, menus)
        menus = self.menu_model.search([("has_no_role", "=", False)])
        self.assertIn(self.menu_a, menus)
        self.assertNotIn(self.menu_orphan, menus)
        self.assertNotIn(self.menu_free, menus)

    def test_action_view_menus(self):
        action = self.role_a.with_user(self.role_manager).action_view_menus()
        menus = self.menu_model.with_context(**action["context"]).search(
            action["domain"]
        )
        self.assertEqual(menus, self.menu_a | self.menu_both)
