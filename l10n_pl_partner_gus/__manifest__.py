# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
{
    "name": "Poland - Partner Data from GUS",
    "summary": "Fill in a Polish contact from its NIP, REGON or KRS, from the GUS REGON register",
    "version": "20.0.1.0.1",
    "author": "Terrabit, Dorin Hongu",
    "website": "https://www.terrabit.ro",
    "category": "Localization",
    "countries": ["pl"],
    "images": ["static/description/main_screenshot.png"],
    "license": "LGPL-3",
    "consultant_sheet": "full",
    "development_status": "Beta",
    # l10n_pl (standard Odoo) holds the MF white-list client (l10n_pl.bank.account.verification)
    "depends": ["mail", "l10n_pl"],
    "data": [
        "views/res_config_settings_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "maintainers": ["dhongu"],
}
