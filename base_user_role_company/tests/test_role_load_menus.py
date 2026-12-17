# Copyright 2026 Akretion
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo.tests.common import HttpCase

from .test_role_common import TestUserRoleCommon


class LoadMenusTests(TestUserRoleCommon, HttpCase):
    def setUp(self):
        super().setUp()
        self.authenticate("company_scoping_test_user", "company_scoping_test_user")

    # Helper methods
    def _get_root_menu_ids(self, companies):
        cids = "-".join(str(cid) for cid in companies.ids)
        self.opener.cookies.set("cids", cids)
        response = self.url_open("/web/webclient/load_menus")
        response.raise_for_status()
        return response.json()["root"]["children"]

    def test_load_menus_menu_per_company(self):
        """Root menus depend on the company the user is browsing"""
        menu_settings = self.env.ref("base.menu_administration")
        self.assertIn(menu_settings.id, self._get_root_menu_ids(self.company1))
        self.assertNotIn(menu_settings.id, self._get_root_menu_ids(self.company2))
