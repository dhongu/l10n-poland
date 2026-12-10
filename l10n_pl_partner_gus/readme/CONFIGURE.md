1. Ask GUS for a production user key: send an e-mail to `regon_bir@stat.gov.pl` with the full name
   of the company, its REGON, a contact person with e-mail and phone, the expected number of
   simultaneous users and, if fixed, the IP addresses of the Odoo server. The key is free.
2. As an administrator, open **Invoicing → Configuration → Settings**, section **Polish
   Localization**, setting **GUS REGON**,
   and enter the key in **GUS API Key**. In a multi-company database, each company has its own key.
3. To try the module without a key, tick **GUS Test Environment**: the GUS test service and its
   public key are used. Its data is complete but frozen (mostly as of 2014) and anonymised.

Optional system parameters: `l10n_pl_partner_gus.timeout` (seconds to wait for GUS, 10 by default)
and `l10n_pl_partner_gus.max_bank_accounts` (above this number of white-list accounts none is
added, 10 by default).
