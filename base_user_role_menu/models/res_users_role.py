# Copyright 2026 Akretion (https://www.akretion.com).
# @author Kévin Roche <kevin.roche@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResUsersRole(models.Model):
    _inherit = "res.users.role"

    menu_ids = fields.Many2many(
        comodel_name="ir.ui.menu",
        string="Accessible Menus",
        compute="_compute_menu_ids",
        help="Menus restricted to the groups of this role.",
    )
    menu_count = fields.Integer(
        compute="_compute_menu_ids",
    )

    def _compute_menu_ids(self):
        menus = self.env["ir.ui.menu"].with_context(**{"ir.ui.menu.full_list": True})
        for role in self:
            implied_groups = role.group_id | role.group_id.trans_implied_ids
            role.menu_ids = menus.search([("groups_id", "in", implied_groups.ids)])
            role.menu_count = len(role.menu_ids)

    def action_view_menus(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Menus — %s", self.name),
            "res_model": "ir.ui.menu",
            "view_mode": "list,form",
            "domain": [("id", "in", self.menu_ids.ids)],
            "context": {"ir.ui.menu.full_list": True},
        }
