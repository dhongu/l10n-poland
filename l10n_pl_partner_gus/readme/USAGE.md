1. As an administrator, open **Invoicing → Configuration → Settings**, section **Polish
   Localization**, and enter the key received from GUS in **GUS API Key** (or tick **GUS Test
   Environment** to try the module with the GUS test service).

   ![Settings, section Polish Localization: the setting GUS REGON with the GUS API Key field filled in and the GUS Test Environment box](static/description/en/01_settings_gus.png)

2. In **Contacts**, create a company contact and type its NIP in **VAT** (or, without a NIP, its
   **REGON** or **KRS**). Click **Fetch from GUS**.

   ![Contact New customer with VAT 5261040828, empty REGON and KRS fields, and the Fetch from GUS button](static/description/en/02_contact_before_fetch.png)

3. The contact is filled in with the registered name and address, the Tax ID, the REGON, the KRS,
   the contact details from GUS and the **VAT Status (PL)** from the white list, with its date.

   ![Contact GŁÓWNY URZĄD STATYSTYCZNY filled in from GUS: address, VAT, REGON and VAT Status Active, with the confirmation notification and the chatter note](static/description/en/03_contact_after_fetch.png)

4. A contact with only its REGON or KRS is found too, and its Tax ID is filled in from GUS.

   ![Contact PRZYKŁAD SPÓŁKA AKCYJNA created with only the REGON 630303738, filled in from GUS with VAT PL7792433421 and KRS 0000140528](static/description/en/04_contact_regon_only.png)

5. On a contact that already had data, the GUS data replaces the name, the address and the
   identifiers; the chatter note lists the previous values.

   ![Chatter note Data fetched from GUS REGON with the previous name, street and city, and the bank account added from the white list](static/description/en/05_chatter_note.png)

6. The bank accounts of the white list that the contact did not have are added on the **Invoicing**
   tab (never deleted); they still have to be trusted for outgoing payments. A company with more than
   10 accounts on the list gets none.

   ![Tab Invoicing: the Bank accounts field with the account added from the white list](static/description/en/06_bank_accounts.png)

7. An entity that ended its activity, was struck off or went bankrupt is filled in with a warning.

   ![Sole trader JAN TESTOWY USŁUGI filled in from GUS, with the warning The entity is not active in REGON since 2024-03-31](static/description/en/07_inactive_warning.png)

8. A NIP unknown to GUS, a missing or refused key, or an unavailable service change nothing and say
   why.

   ![Dialog No entity found in REGON for NIP 1231231237](static/description/en/08_not_found_error.png)

9. In the contacts list, group by **PL VAT Status** or use the filters **PL VAT: Active** and **PL
   VAT: Not Active**.

   ![Contacts list grouped by PL VAT Status: the group Active with three companies and the group Not registered with JAN TESTOWY USŁUGI](static/description/en/09_contacts_vat_status.png)
