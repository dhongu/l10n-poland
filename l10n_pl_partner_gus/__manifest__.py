# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
{
    "name": "Poland - Partner Data from GUS",
    "summary": "Fill in a Polish contact from its NIP, REGON or KRS, from the GUS REGON register",
    "version": "19.0.1.0.3",
    "author": "Terrabit, Dorin Hongu",
    "website": "https://www.terrabit.ro",
    "category": "Localization",
    "countries": ["pl"],
    "images": ["static/description/main_screenshot.png"],
    "license": "LGPL-3",
    "consultant_sheet": "full",
    "development_status": "Beta",
    # l10n_pl_bank_verification: standard Odoo module (odoo/addons), checks the accounts at payment
    "depends": ["mail", "l10n_pl", "l10n_pl_bank_verification"],
    "data": [
        "views/res_config_settings_views.xml",
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "maintainers": ["dhongu"],
}
