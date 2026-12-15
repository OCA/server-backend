# Copyright 2014 ABF OSIELL <http://osiell.com>
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
import datetime

from odoo import fields
from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


class TestUserRoleCommon(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_model = cls.env["res.users"]
        cls.role_model = cls.env["res.users.role"]
        cls.wiz_model = cls.env["wizard.groups.into.role"]

        cls.company1 = cls.env.ref("base.main_company")
        cls.company2 = cls.env["res.company"].create({"name": "company2"})
        cls.default_user = cls.env.ref("base.default_user")
        cls.user_id = cls.user_model.create(
            {"name": "USER TEST (ROLES)", "login": "user_test_roles"}
        )

        # ROLE_1
        cls.group_user_id = cls.env.ref("base.group_user")
        cls.group_no_one_id = cls.env.ref("base.group_no_one")
        vals = {
            "name": "ROLE_1",
            "implied_ids": [(6, 0, [cls.group_user_id.id, cls.group_no_one_id.id])],
        }
        cls.role1_id = cls.role_model.create(vals)

        # ROLE_2
        # Must have group_user in order to have sufficient groups. Check:
        # github.com/odoo/odoo/commit/c3717f3018ce0571aa41f70da4262cc946d883b4
        cls.group_multi_currency_id = cls.env.ref("base.group_multi_currency")
        cls.group_settings_id = cls.env.ref("base.group_system")
        vals = {
            "name": "ROLE_2",
            "implied_ids": [
                (
                    6,
                    0,
                    [
                        cls.group_user_id.id,
                        cls.group_multi_currency_id.id,
                        cls.group_settings_id.id,
                    ],
                )
            ],
        }
        cls.role2_id = cls.role_model.create(vals)

        # Setup for multi-company testing
        cls.multicompany_user_1 = cls.user_model.create(
            {
                "name": "multicompany_user_1",
                "company_id": cls.company1.id,
                "company_ids": [(6, 0, [cls.company1.id, cls.company2.id])],
                "groups_id": [(6, 0, cls.env.ref("base.group_erp_manager").ids)],
                "login": "multicompany_user_1",
            }
        )
        cls.multicompany_user_2 = cls.user_model.create(
            {
                "name": "multicompany_user_2",
                "company_id": cls.company2.id,
                "company_ids": [(6, 0, [cls.company2.id])],
                "groups_id": [(6, 0, cls.env.ref("base.group_user").ids)],
                "login": "multicompany_user_2",
            }
        )
        cls.multicompany_role = cls.role_model.create(
            {
                "name": "MULTICOMPANY_ROLE",
                "implied_ids": [(6, 0, [cls.group_user_id.id])],
                "line_ids": [(0, 0, {"user_id": cls.multicompany_user_2.id})],
            }
        )


class TestUserRole(TestUserRoleCommon):
    def test_role_1(self):
        self.user_id.write({"role_line_ids": [(0, 0, {"role_id": self.role1_id.id})]})
        user_group_ids = sorted({group.id for group in self.user_id.groups_id})
        role_group_ids = self.role1_id.trans_implied_ids.ids
        role_group_ids.append(self.role1_id.group_id.id)
        role_group_ids = sorted(set(role_group_ids))
        self.assertEqual(user_group_ids, role_group_ids)

    def test_role_2(self):
        self.user_id.write({"role_line_ids": [(0, 0, {"role_id": self.role2_id.id})]})
        user_group_ids = sorted({group.id for group in self.user_id.groups_id})
        role_group_ids = self.role2_id.trans_implied_ids.ids
        role_group_ids.append(self.role2_id.group_id.id)
        role_group_ids = sorted(set(role_group_ids))
        self.assertEqual(user_group_ids, role_group_ids)

    def test_role_1_2(self):
        self.user_id.write(
            {
                "role_line_ids": [
                    (0, 0, {"role_id": self.role1_id.id}),
                    (0, 0, {"role_id": self.role2_id.id}),
                ]
            }
        )
        user_group_ids = sorted({group.id for group in self.user_id.groups_id})
        role1_group_ids = self.role1_id.trans_implied_ids.ids
        role1_group_ids.append(self.role1_id.group_id.id)
        role2_group_ids = self.role2_id.trans_implied_ids.ids
        role2_group_ids.append(self.role2_id.group_id.id)
        role_group_ids = sorted(set(role1_group_ids + role2_group_ids))
        self.assertEqual(user_group_ids, role_group_ids)

    def test_role_1_2_with_dates(self):
        today_str = fields.Date.today()
        today = fields.Date.from_string(today_str)
        yesterday = today - datetime.timedelta(days=1)
        yesterday_str = fields.Date.to_string(yesterday)
        self.user_id.write(
            {
                "role_line_ids": [
                    # Role 1 should be enabled
                    (0, 0, {"role_id": self.role1_id.id, "date_from": today_str}),
                    # Role 2 should be disabled
                    (0, 0, {"role_id": self.role2_id.id, "date_to": yesterday_str}),
                ]
            }
        )
        user_group_ids = sorted({group.id for group in self.user_id.groups_id})
        role1_group_ids = self.role1_id.trans_implied_ids.ids
        role1_group_ids.append(self.role1_id.group_id.id)
        role_group_ids = sorted(set(role1_group_ids))
        self.assertEqual(user_group_ids, role_group_ids)

    def test_role_unlink(self):
        # Get role1 and role2 groups
        role1_groups = self.role1_id.trans_implied_ids | self.role1_id.group_id
        role2_groups = self.role2_id.trans_implied_ids | self.role2_id.group_id

        # Configure the user with role1 and role2
        self.user_id.write(
            {
                "role_line_ids": [
                    (0, 0, {"role_id": self.role1_id.id}),
                    (0, 0, {"role_id": self.role2_id.id}),
                ]
            }
        )
        # Check user has groups from role1 and role2
        self.assertLessEqual(role1_groups, self.user_id.groups_id)
        self.assertLessEqual(role2_groups, self.user_id.groups_id)
        # Remove role2
        self.role2_id.unlink()
        # Check user has groups from only role1
        self.assertLessEqual(role1_groups, self.user_id.groups_id)
        self.assertFalse(role2_groups <= self.user_id.groups_id)
        # Remove role1
        self.role1_id.unlink()
        # Check user has no groups from role1 and role2
        self.assertFalse(role1_groups <= self.user_id.groups_id)
        self.assertFalse(role2_groups <= self.user_id.groups_id)

    def test_role_line_unlink(self):
        # Get role1 and role2 groups
        role1_groups = self.role1_id.trans_implied_ids | self.role1_id.group_id
        role2_groups = self.role2_id.trans_implied_ids | self.role2_id.group_id

        # Configure the user with role1 and role2
        self.user_id.write(
            {
                "role_line_ids": [
                    (0, 0, {"role_id": self.role1_id.id}),
                    (0, 0, {"role_id": self.role2_id.id}),
                ]
            }
        )
        # Check user has groups from role1 and role2
        self.assertLessEqual(role1_groups, self.user_id.groups_id)
        self.assertLessEqual(role2_groups, self.user_id.groups_id)
        # Remove role2 from the user
        self.user_id.role_line_ids.filtered(
            lambda rl: rl.role_id.id == self.role2_id.id
        ).unlink()
        # Check user has groups from only role1
        self.assertLessEqual(role1_groups, self.user_id.groups_id)
        self.assertFalse(role2_groups <= self.user_id.groups_id)
        # Remove role1 from the user
        self.user_id.role_line_ids.filtered(
            lambda rl: rl.role_id.id == self.role1_id.id
        ).unlink()
        # Check user has no groups from role1 and role2
        self.assertFalse(role1_groups <= self.user_id.groups_id)
        self.assertFalse(role2_groups <= self.user_id.groups_id)

    def test_default_user_roles(self):
        self.default_user.write(
            {
                "role_line_ids": [
                    (0, 0, {"role_id": self.role1_id.id}),
                    (0, 0, {"role_id": self.role2_id.id}),
                ]
            }
        )
        user = self.user_model.create(
            {"name": "USER TEST (DEFAULT ROLES)", "login": "user_test_default_roles"}
        )
        roles = self.role_model.browse([self.role1_id.id, self.role2_id.id])
        self.assertEqual(user.role_ids, roles)

    def test_group_multi_company_write_link(self):
        group = self.env.ref("base.group_multi_company")
        self.assertNotIn(
            group,
            self.multicompany_user_2.groups_id,
            "should not have base.group_multi_company",
        )
        self.multicompany_user_2.write(
            {"company_ids": [Command.link(self.company1.id)]}
        )
        self.assertIn(
            group,
            self.multicompany_user_2.groups_id,
            "should have base.group_multi_company",
        )

    def test_group_multi_company_write_unlink(self):
        group = self.env.ref("base.group_multi_company")
        self.assertIn(
            group,
            self.multicompany_user_1.groups_id,
            "should have base.group_multi_company",
        )
        self.multicompany_user_1.write(
            {"company_ids": [Command.unlink(self.company2.id)]}
        )
        self.assertNotIn(
            group,
            self.multicompany_user_1.groups_id,
            "should not have base.group_multi_company",
        )

    def test_role_multicompany(self):
        """Test AccessError when admin-like user accesses a role"""
        role = self.multicompany_role.with_user(self.multicompany_user_1)
        # Dummy read to check that multicompany user 1 has read access
        role.read()
        # Dummy read to check that multicompany user 1 has read access on the
        # whole role, even if it's using a different company than multicompany
        # user 2 (which is included in the role)
        role.with_context(allowed_company_ids=self.company1.ids).read()
        # Downgrade multicompany user 1 to common user
        self.multicompany_user_1.write(
            {"groups_id": [(6, 0, self.env.ref("base.group_user").ids)]}
        )
        # Check that the user cannot read multicompany data again since it lost
        # its admin privileges
        with self.assertRaisesRegex(
            AccessError, "You are not allowed to access 'User Role'"
        ):
            role.read()

    def test_create_role_from_user(self):
        # Use a wizard instance to create a new role based on the user.
        # We use assign_to_user = False, as otherwise this module forcibly
        # assigns the role's groups to the user, which would make this
        # test useless.
        wizard = self.env["wizard.create.role.from.user"].create(
            {
                "name": "Role for user (without assign)",
                "assign_to_user": False,
            }
        )
        result = wizard.with_context(active_ids=[self.user_id.id]).create_from_user()

        # Check that the role has the same groups as the user
        role_id = result["res_id"]
        role = self.role_model.browse([role_id])
        user_group_ids = sorted(set(self.user_id.groups_id.ids))
        role_group_ids = sorted(set(role.trans_implied_ids.ids))
        self.assertEqual(user_group_ids, role_group_ids)

    def test_show_alert_computation(self):
        """Test the computation of the `show_alert` field."""
        self.user_id.write({"role_line_ids": [(0, 0, {"role_id": self.role1_id.id})]})
        self.assertTrue(self.user_id.show_alert)

        # disable role
        self.user_id.role_line_ids.unlink()
        self.assertFalse(self.user_id.show_alert)

    def test_group_groups_into_role(self):
        user_group_ids = self.user_id.groups_id.ids
        # Check that there is not a role with name: Test Role
        self.assertFalse(self.role_model.search([("name", "=", "Test Role")]))
        # Call create_role function to group groups into a role
        wizard = self.wiz_model.with_context(active_ids=user_group_ids).create(
            {"name": "Test Role"}
        )
        res = wizard.create_role()
        # Check that a role with name: Test Role has been created
        new_role = self.env[res["res_model"]].browse(res["res_id"])
        self.assertEqual(new_role.name, "Test Role")
        # Check that the role has the correct groups (even if the order is not equal)
        self.assertEqual(set(new_role.implied_ids.ids), set(user_group_ids))

    def test_role_default_user(self):
        """
        Test that portal user has the right role and groups based on the portal
        template.
        """
        self.default_user.write(
            {
                "role_line_ids": [
                    (0, 0, {"role_id": self.role1_id.id}),
                    (0, 0, {"role_id": self.role2_id.id}),
                ]
            }
        )

        portal_template = self.env.ref("base.template_portal_user_id")
        portal_group = self.env.ref("base.group_portal")
        vals = {
            "name": "Portal Role",
            "implied_ids": [(6, 0, [portal_group.id])],
        }
        portal_role = self.role_model.create(vals)
        portal_template.write({"role_line_ids": [(0, 0, {"role_id": portal_role.id})]})
        portal_user = portal_template.copy(
            {
                "name": "New portal user",
                "active": True,
            }
        )
        portal_user = portal_user.with_context(active_test=False)
        self.assertNotIn(self.group_user_id, set(portal_user.groups_id))
        self.assertIn(portal_role.group_id, set(portal_user.groups_id))


@tagged("post_install", "-at_install")
class TestUserRoleMail(TestUserRoleCommon):
    def test_notification_type_not_reset(self):
        """Test that roles don't reset notification settings."""
        if self.env["ir.module.module"]._get("mail").state != "installed":
            self.skipTest("Mail module is not installed.")
        notification_group = self.env.ref("mail.group_mail_notification_type_inbox")
        self.assertNotIn(notification_group, self.user_id.groups_id)
        self.user_id.notification_type = "inbox"
        self.assertIn(notification_group, self.user_id.groups_id)
        self.user_id.write(
            {"role_line_ids": [Command.create({"role_id": self.role1_id.id})]}
        )
        self.assertIn(notification_group, self.user_id.groups_id)

    def test_notification_type_not_forced(self):
        """Test that a role implying the inbox group does not force it.

        The notification type is a preference of the user, not of their roles:
        picking "Handle by Emails" removes the group, and the sync used to hand
        it straight back within the same write, so the stored value computed
        from it went back to ``inbox`` and the choice could not be made at all.
        """
        if self.env["ir.module.module"]._get("mail").state != "installed":
            self.skipTest("Mail module is not installed.")
        notification_group = self.env.ref("mail.group_mail_notification_type_inbox")
        role = self.role_model.create(
            {
                "name": "ROLE_INBOX",
                "implied_ids": [
                    Command.set([self.group_user_id.id, notification_group.id])
                ],
            }
        )
        self.user_id.write({"role_line_ids": [Command.create({"role_id": role.id})]})
        self.user_id.write({"notification_type": "inbox"})
        self.assertEqual(self.user_id.notification_type, "inbox")

        self.user_id.write({"notification_type": "email"})
        self.assertEqual(self.user_id.notification_type, "email")

        self.user_id.write({"name": "USER TEST (ROLES) renamed"})
        self.assertEqual(self.user_id.notification_type, "email")

    def test_notification_type_reset(self):
        """When user is demoted to share user, update notification settings.

        The issue only occurs when the writing user is not the superuser, and
        if an intermittent flush is triggered by for instance
        `_check_one_user_type` in website's res.users override. This triggers
        constraint res_users_notification_type as Odoo has not yet recomputed
        this at that point.
        """
        # Notification settings depend on mail being installed
        if self.env["ir.module.module"]._get("mail").state != "installed":
            self.skipTest("Mail module is not installed.")

        # Set up a non-superuser user
        admin_user = self.env["res.users"].create(
            {
                "name": "Some admin",
                "login": "admin@example.com",
            },
        )
        admin_user.groups_id += self.env.ref("base.group_system")

        self.user_id.write(
            {
                "role_line_ids": [Command.create({"role_id": self.role1_id.id})],
                "notification_type": "inbox",
            },
        )

        # As non-superuser, delete all roles from the user
        user = self.user_id.with_user(admin_user)
        user.write(
            {
                "role_line_ids": [
                    Command.delete(rl.id) for rl in self.user_id.role_line_ids
                ],
            },
        )
        # Database constraint has not been triggered
        self.assertEqual(user.notification_type, "email")
