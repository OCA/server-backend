# Copyright 2021 Open Source Integrators
# Copyright 2026 Akretion
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
from datetime import timedelta

from odoo import fields

from .test_role_common import TestUserRoleCommon


class TestUserRoleDates(TestUserRoleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # We do not test multi-company here, only roles enabling per dates
        cls.test_user.role_line_ids.company_ids = False

    # Helper method
    def _set_role_date(self, role, days):
        # Set a 'date_to' on 'role'
        role_line = self.test_user.role_line_ids.filtered(lambda x: x.role_id == role)
        role_line.date_to = fields.Date.today() + timedelta(days=days)

        # Return the active groups within 'tested_groups'
        tested_groups = self.group_settings | self.group_user
        return self.test_user.group_ids.filtered(lambda x: x in tested_groups)

    def test_enabled_role_is_used(self):
        """User should be in both groups because date_to is in the future"""
        active_groups = self._set_role_date(self.role_user, days=+1)

        # Display on res.users's form
        self.assertIn(self.group_settings, active_groups)
        self.assertIn(self.group_user, active_groups)

        # Effective permissions
        self.assertTrue(self.browsing_user.has_group("base.group_user"))
        self.assertTrue(self._check_access())

    def test_disabled_role_is_not_used(self):
        """User should not be in group_settings because date_to is in the past"""
        active_groups = self._set_role_date(self.role_settings, days=-1)

        # Display on res.users's form
        self.assertIn(self.group_user, active_groups)  # just a safeguard
        self.assertNotIn(self.group_settings, active_groups)

        # Effective permissions
        self.assertTrue(self.browsing_user.has_group("base.group_user"))
        self.assertFalse(self._check_access())
