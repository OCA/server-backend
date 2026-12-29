# Copyright 2026 Akretion
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import api, models, tools


class IrUiMenu(models.Model):
    _inherit = "ir.ui.menu"

    @api.model
    @tools.ormcache(
        "self.env.uid",
        "debug",
        "self.env.lang",
        "tuple(self.env.companies.ids)",
    )
    def load_menus(self, debug):
        """
        Add `self.env.companies` as condition for cache invalidation.
        Calling the undecorated method (`__wrapped__`):
        - allows to bypass the cache of parent's method;
        - assumes that super().load_menus is the one of `base`
          => an override in a module before this one would raise AttributeError.
        """
        return super().load_menus.__wrapped__(self, debug)
