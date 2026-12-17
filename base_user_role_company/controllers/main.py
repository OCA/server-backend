# Copyright (C) 2022 Open Source Integrators
# Copyright (C) 2026 Akretion
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.home import Home


class HomeExtended(Home):
    @http.route()
    def web_load_menus(self, *args, **kwargs):
        """
        Ensure the menuitems are updated when changing the active company.
        *Known issue*: on logout & re-login, without browser refresh, the user could see
                       wrong menus
        """
        # Pass 'allowed_company_ids' to the context so the `all_group_ids` computes well
        if request.env.user.role_line_ids:
            cids_str = request.httprequest.cookies.get("cids", "")
            cids = [
                int(c)
                for c in cids_str.split("-")
                if c.isdigit() and int(c) in set(request.env.user._get_company_ids())
            ]
            request.update_context(
                allowed_company_ids=cids or [request.env.user.company_id.id]
            )
        response = super().web_load_menus(*args, **kwargs)
        return response
