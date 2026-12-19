import os
from datetime import date, datetime
import pandas as pd
import streamlit as st
import plotly.express as px
from supabase import create_client, Client

st.set_page_config(page_title="My Credit Card Dashboard", page_icon="💳", layout="wide")

st.title("💳 Credit Card Spending Dashboard")
st.caption("Private, multi-card expense tracking. Add purchases once; totals update automatically.")

url = st.secrets.get("SUPABASE_URL", os.getenv("SUPABASE_URL", ""))
key = st.secrets.get("SUPABASE_ANON_KEY", os.getenv("SUPABASE_ANON_KEY", ""))
if not url or not key:
    st.error("Add SUPABASE_URL and SUPABASE_ANON_KEY in Streamlit secrets before running.")
    st.stop()

@st.cache_resource
def get_client():
    return create_client(url, key)

supabase: Client = get_client()

if "session" not in st.session_state:
    st.session_state.session = None
if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.session:
    st.subheader("Sign in")
    mode = st.radio("Account", ["Sign in", "Create account"], horizontal=True)
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button(mode, type="primary"):
        try:
            if mode == "Create account":
                result = supabase.auth.sign_up({"email": email, "password": password})
            else:
                result = supabase.auth.sign_in_with_password({"email": email, "password": password})
            if result.session:
                st.session_state.session = result.session
                st.session_state.user = result.user
                st.rerun()
            else:
                st.info("Check your email for the confirmation link, then sign in.")
        except Exception as e:
            st.error(f"Authentication failed: {e}")
    st.stop()

# Re-authenticate client with the current user's access token so RLS applies.
try:
    supabase.postgrest.auth(st.session_state.session.access_token)
except Exception:
    pass

user_id = st.session_state.user.id

with st.sidebar:
    st.header("Settings")
    st.write(f"Signed in as **{st.session_state.user.email}**")
    if st.button("Sign out"):
        try:
            supabase.auth.sign_out()
        finally:
            st.session_state.session = None
            st.session_state.user = None
            st.rerun()

    st.subheader("Cards")
    st.caption("Add or rename your three cards in the Cards section.")

def load_cards():
    res = supabase.table("cards").select("*").eq("user_id", user_id).order("created_at").execute()
    return res.data or []

def load_transactions():
    res = supabase.table("transactions").select("*").eq("user_id", user_id).order("spent_on", desc=True).execute()
    return res.data or []

cards = load_cards()
if not cards:
    st.info("Start by adding your cards and monthly budget below.")
    with st.form("first_card"):
        c1 = st.text_input("First card name", "Card 1")
        c2 = st.text_input("Second card name", "Card 2")
        c3 = st.text_input("Third card name", "Card 3")
        budget = st.number_input("Combined monthly spending budget (₹)", min_value=0.0, value=50000.0, step=1000.0)
        if st.form_submit_button("Save setup"):
            try:
                for name in [c1, c2, c3]:
                    if name.strip():
                        supabase.table("cards").insert({"user_id": user_id, "name": name.strip(), "credit_limit": 0}).execute()
                supabase.table("profiles").upsert({"id": user_id, "monthly_budget": budget}).execute()
                st.rerun()
            except Exception as e:
                st.error(f"Could not save setup: {e}")
    st.stop()

profile_res = supabase.table("profiles").select("*").eq("id", user_id).limit(1).execute()
profile = (profile_res.data or [{}])[0]
budget_default = float(profile.get("monthly_budget") or 50000)
with st.sidebar:
    budget = st.number_input("Combined monthly budget (₹)", min_value=0.0, value=budget_default, step=1000.0)
    if st.button("Save budget"):
        supabase.table("profiles").upsert({"id": user_id, "monthly_budget": budget}).execute()
        st.success("Budget saved.")

txs = load_transactions()
df = pd.DataFrame(txs)
if not df.empty:
    df["spent_on"] = pd.to_datetime(df["spent_on"]).dt.date
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
else:
    df = pd.DataFrame(columns=["id", "spent_on", "card_id", "merchant", "category", "amount", "notes"])

card_map = {c["id"]: c["name"] for c in cards}
df["card_name"] = df["card_id"].map(card_map) if not df.empty else pd.Series(dtype=str)

today = date.today()
month_choice = st.date_input("Choose any date in the month", value=today)
month_start = month_choice.replace(day=1)
if month_start.month == 12:
    next_month = month_start.replace(year=month_start.year+1, month=1)
else:
    next_month = month_start.replace(month=month_start.month+1)

month_df = df[(df["spent_on"] >= month_start) & (df["spent_on"] < next_month)] if not df.empty else df
spent = float(month_df["amount"].sum()) if not month_df.empty else 0.0
remaining = budget - spent
m1, m2, m3, m4 = st.columns(4)
m1.metric("Total spent this month", f"₹{spent:,.2f}")
m2.metric("Monthly budget", f"₹{budget:,.2f}")
m3.metric("Budget remaining", f"₹{remaining:,.2f}", delta=f"₹{remaining:,.2f}")
m4.metric("Transactions", f"{len(month_df)}")

if budget > 0:
    st.progress(min(max(spent / budget, 0), 1), text=f"{spent / budget:.1%} of monthly budget used")
elif spent > 0:
    st.warning("Set a monthly budget to track your budget usage.")

left, right = st.columns(2)
with left:
    st.subheader("Spending by card")
    if not month_df.empty:
        by_card = month_df.groupby("card_name", as_index=False)["amount"].sum()
        st.plotly_chart(px.bar(by_card, x="card_name", y="amount", labels={"card_name":"Card","amount":"Spend (₹)"}), use_container_width=True)
    else:
        st.caption("No spending recorded for this month.")
with right:
    st.subheader("Spending by category")
    if not month_df.empty:
        by_cat = month_df.groupby("category", as_index=False)["amount"].sum()
        st.plotly_chart(px.pie(by_cat, names="category", values="amount", hole=.45), use_container_width=True)
    else:
        st.caption("Category totals appear after you add transactions.")

st.subheader("Add a transaction")
with st.form("add_transaction", clear_on_submit=True):
    a, b, c = st.columns(3)
    spent_on = a.date_input("Date", value=today)
    card_name = b.selectbox("Card", [c["name"] for c in cards])
    amount = c.number_input("Amount (₹)", min_value=0.01, value=100.0, step=50.0)
    d, e = st.columns(2)
    merchant = d.text_input("Merchant / description")
    category = e.selectbox("Category", ["Food & Dining", "Groceries", "Fuel & Transport", "Shopping", "Bills & Utilities", "Travel", "Entertainment", "Healthcare", "Subscriptions", "Cash/ATM", "Other"])
    notes = st.text_input("Notes (optional)")
    if st.form_submit_button("Add expense", type="primary"):
        selected = next(c for c in cards if c["name"] == card_name)
        try:
            supabase.table("transactions").insert({
                "user_id": user_id, "spent_on": str(spent_on), "card_id": selected["id"],
                "merchant": merchant, "category": category, "amount": amount, "notes": notes
            }).execute()
            st.success("Transaction added.")
            st.rerun()
        except Exception as e:
            st.error(f"Could not add transaction: {e}")


st.subheader("Import transactions from CSV")
st.caption("Upload a CSV with columns: date, card, merchant, category, amount, notes. Dates should be YYYY-MM-DD. Card values must match your card names.")
uploaded = st.file_uploader("Choose transaction CSV", type=["csv"], key="csv_import")
if uploaded is not None:
    try:
        import_df = pd.read_csv(uploaded)
        required = {"date", "card", "merchant", "category", "amount"}
        missing = required - {str(c).strip().lower() for c in import_df.columns}
        if missing:
            st.error("Missing required columns: " + ", ".join(sorted(missing)))
        else:
            import_df.columns = [str(c).strip().lower() for c in import_df.columns]
            if "notes" not in import_df.columns:
                import_df["notes"] = ""
            import_df["date"] = pd.to_datetime(import_df["date"], errors="coerce").dt.date
            import_df["amount"] = pd.to_numeric(import_df["amount"], errors="coerce")
            valid_card_names = {c["name"] for c in cards}
            invalid = import_df[
                import_df["date"].isna() |
                import_df["amount"].isna() |
                (import_df["amount"] <= 0) |
                (~import_df["card"].astype(str).isin(valid_card_names))
            ]
            st.dataframe(import_df.head(20), use_container_width=True, hide_index=True)
            if not invalid.empty:
                st.error(f"{len(invalid)} row(s) need correction. Check dates, positive amounts and exact card names.")
            elif import_df.empty:
                st.warning("The CSV has no transaction rows.")
            else:
                st.success(f"{len(import_df)} valid transaction(s) ready to import.")
                if st.button("Import these transactions", type="primary"):
                    card_ids = {c["name"]: c["id"] for c in cards}
                    payload = []
                    for _, row in import_df.iterrows():
                        payload.append({
                            "user_id": user_id,
                            "spent_on": str(row["date"]),
                            "card_id": card_ids[str(row["card"])],
                            "merchant": str(row.get("merchant", "") or ""),
                            "category": str(row.get("category", "Other") or "Other"),
                            "amount": float(row["amount"]),
                            "notes": str(row.get("notes", "") or "")
                        })
                    try:
                        # Insert in manageable batches.
                        for start in range(0, len(payload), 100):
                            supabase.table("transactions").insert(payload[start:start+100]).execute()
                        st.success(f"Imported {len(payload)} transaction(s).")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Import stopped: {e}")
    except Exception as e:
        st.error(f"Could not read CSV: {e}")

with st.expander("Download a CSV template"):
    template = "date,card,merchant,category,amount,notes\\n2026-12-19,Card 1,Coffee,Food & Dining,250,Example row\\n"
    st.download_button("Download CSV template", template, "transaction_import_template.csv", "text/csv")

st.subheader("Recent transactions")
if not df.empty:
    show = df[["spent_on", "card_name", "merchant", "category", "amount", "notes"]].copy()
    show = show.rename(columns={"spent_on":"Date", "card_name":"Card", "merchant":"Description", "category":"Category", "amount":"Amount (₹)", "notes":"Notes"})
    st.dataframe(show, use_container_width=True, hide_index=True)
    st.download_button("Download transactions as CSV", show.to_csv(index=False).encode("utf-8"), "credit_card_transactions.csv", "text/csv")
else:
    st.caption("Your transaction list is empty.")

with st.expander("Manage cards and credit limits"):
    for card in cards:
        with st.form(f"card_{card['id']}"):
            new_name = st.text_input("Card name", value=card["name"])
            limit = st.number_input("Credit limit (₹)", min_value=0.0, value=float(card.get("credit_limit") or 0), step=1000.0)
            if st.form_submit_button("Update card"):
                supabase.table("cards").update({"name":new_name.strip(), "credit_limit":limit}).eq("id",card["id"]).eq("user_id",user_id).execute()
                st.rerun()
