# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_pl_gus_api_key = fields.Char(
        string="GUS API Key",
        groups="base.group_system",
        help="User key of the GUS REGON service (BIR), free on request at regon_bir@stat.gov.pl.",
    )
    l10n_pl_gus_test_mode = fields.Boolean(
        string="GUS Test Environment",
        groups="base.group_system",
        help="Use the GUS test environment with its public key: a full but frozen and anonymised database.",
    )
