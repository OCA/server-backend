# Copyright 2021 Open Source Integrators
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).


from odoo import Command
from odoo.tests.common import TransactionCase


class TestUserRoleCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company1 = cls.env.ref("base.main_company")
        cls.company2 = cls.env["res.company"].create({"name": "company2"})

        # By convenience, we will use the model 'ir.model.access' in the tests
        # and check the accesses to it, because this model is only readable
        # by 'base.group_erp_manager'
        cls.group_settings = cls.env.ref("base.group_erp_manager")
        cls.group_user = cls.env.ref("base.group_user")
        cls.Role = cls.env["res.users.role"]
        cls.role_user = cls.Role.create({"name": "Role - user (all companies)"})
        cls.role_user.implied_ids |= cls.group_user
        cls.role_settings = cls.Role.create({"name": "Role - admin (company1 only)"})
        cls.role_settings.implied_ids |= cls.group_settings

        cls.test_user = cls.env["res.users"].create(
            {
                "name": "Test user",
                "login": "company_scoping_test_user",
                "password": "company_scoping_test_user",
                "company_id": cls.company1.id,
                "company_ids": (cls.company1 | cls.company2).ids,
                "role_line_ids": [
                    Command.create({"role_id": cls.role_user.id}),
                    Command.create(
                        {
                            "role_id": cls.role_settings.id,
                            "company_ids": cls.company1.ids,
                        }
                    ),
                ],
            }
        )
        # with_user() is important for the hook of `_compute_all_group_ids`
        cls.browsing_user = cls.test_user.with_user(cls.test_user)

    # Helper method
    def _check_access(self, browsing_companies=None):
        return (
            self.env["ir.model.access"]
            .with_user(self.test_user)
            .with_context(
                allowed_company_ids=(browsing_companies or self.env["res.company"]).ids
            )
            .check("ir.model.access", "read", raise_exception=False)
        )
