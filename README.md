# monthly_expense

# Private Credit Card Spending Dashboard

An open-source Streamlit dashboard for tracking three credit cards, daily purchases, category totals and a combined monthly budget. Data is stored in Supabase with Row Level Security (RLS), so each signed-in user can access only their own records.

## Features
- Email/password sign-up and sign-in
- Three-card setup and editable card names / credit limits
- Combined monthly spending budget
- Daily transaction entry
- Monthly total, budget remaining, card-wise and category-wise charts
- CSV transaction import with validation and downloadable template
- Recent transactions and CSV export

## Deploy online (free tiers may be available; provider limits can change)

1. Create a private Supabase project at https://supabase.com.
password: ES5jwzTgNq1qqd7p
2. Open the Supabase SQL Editor and run `supabase_schema.sql`.
3. In Supabase project settings, copy the Project URL and the `anon` / publishable key. **Never use the service-role key.**
4. Create a GitHub repository and upload `app.py`, `requirements.txt`, and `supabase_schema.sql`.
5. Create a Streamlit Community Cloud app from that repository, selecting `app.py` as the entry point.
6. In Streamlit app Settings → Secrets, add:

   ```toml
   SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
   SUPABASE_ANON_KEY = "YOUR_SUPABASE_ANON_OR_PUBLISHABLE_KEY"
   ```

7. Deploy. Open the app URL on your phone or computer and create your account.

## CSV import format
Use columns `date,card,merchant,category,amount,notes`. Dates should be `YYYY-MM-DD`; card names must exactly match the names configured in the dashboard. Amounts must be positive numbers. Export a template from inside the app before importing. Review your CSV before upload; importing the same file twice will create duplicate transactions.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` as environment variables or Streamlit secrets first.

## Privacy and security
- Keep the GitHub repository private if you do not want the source code publicly visible. The app can still be deployed.
- Never commit `.streamlit/secrets.toml`, passwords, tokens, or Supabase service-role keys.
- Supabase RLS policies in the SQL file restrict records to the authenticated owner.
- Use a strong, unique password and enable available account security options.
- This app does not connect directly to your banks or fetch transactions automatically; you enter transactions manually.
- Back up/export your CSV periodically. Review hosting and database provider terms and limits before relying on them.
