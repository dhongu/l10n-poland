# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    l10n_pl_gus_api_key = fields.Char(related="company_id.l10n_pl_gus_api_key", readonly=False)
    l10n_pl_gus_test_mode = fields.Boolean(related="company_id.l10n_pl_gus_test_mode", readonly=False)
