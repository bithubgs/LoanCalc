import datetime
import io
from dateutil.relativedelta import relativedelta
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="საბანკო სესხის კალკულატორი",
    page_icon="🏦",
    layout="wide",
)

st.title("🏦 საბანკო სესხის კალკულატორი")
st.caption("შეიყვანეთ სესხის პარამეტრები გვერდით პანელში, ხოლო ცხრილის „წინსწრებით გადახდა“ სვეტში — დამატებითი გადახდები.")

# --- გვერდითი პანელი (შესაყვანი პარამეტრები) ---
with st.sidebar:
    st.header("სესხის პარამეტრები")
    loan_amount = st.number_input(
        "სესხის მოცულობა (₾)",
        min_value=100.0,
        value=215000.0,
        step=1000.0,
        format="%.2f",
    )
    annual_rate = st.number_input(
        "წლიური პროცენტი (%)",
        min_value=0.0,
        max_value=100.0,
        value=10.0,
        step=0.1,
        format="%.2f",
    )
    years = st.number_input(
        "სესხის პერიოდი (წელი)",
        min_value=1.0,
        max_value=40.0,
        value=20.0,
        step=1.0,
        format="%.1f",
    )
    start_date = st.date_input(
        "საწყისი თარიღი",
        value=datetime.date(2026, 12, 18),
    )

    if st.button("წინსწრებით გადახდების გასუფთავება"):
        st.session_state["extra_payments"] = {}
        st.rerun()

# --- საწყისი პარამეტრების გამოთვლა ---
monthly_rate = (annual_rate / 100.0) / 12.0
planned_months = int(round(years * 12))

if monthly_rate > 0:
    monthly_payment = loan_amount * (monthly_rate * (1 + monthly_rate) ** planned_months) / ((1 + monthly_rate) ** planned_months - 1)
else:
    monthly_payment = loan_amount / planned_months

# სესიაში ვინახავთ წინსწრებით გადახდებს {თვე: თანხა}
if "extra_payments" not in st.session_state:
    st.session_state["extra_payments"] = {}

extra_dict = st.session_state["extra_payments"]

# --- გრაფიკის გენერირების ფუნქცია ---
def build_schedule(principal, m_rate, m_payment, s_date, extras):
    rows = []
    balance = principal
    month = 1
    max_limit = 600  # უსაფრთხოების ლიმიტი (50 წელი)

    while balance > 0.005 and month <= max_limit:
        pay_date = s_date + relativedelta(months=month)
        interest = round(balance * m_rate, 2)
        scheduled = min(m_payment, balance + interest)
        extra = float(extras.get(month, 0.0) or 0.0)
        total_payment = min(scheduled + extra, balance + interest)
        principal_paid = total_payment - interest
        ending_balance = max(0.0, balance - principal_paid)

        rows.append({
            "№": month,
            "გადახდის თარიღი": pay_date,
            "საწყისი ნაშთი": round(balance, 2),
            "გეგმიური გადახდა": round(scheduled, 2),
            "წინსწრებით გადახდა": round(extra, 2),
            "სულ გადახდა": round(total_payment, 2),
            "ძირი": round(principal_paid, 2),
            "პროცენტი": round(interest, 2),
            "საბოლოო ნაშთი": round(ending_balance, 2),
        })

        balance = ending_balance
        month += 1

    return pd.DataFrame(rows)

# გრაფიკის დათვლა მიმდინარე წინსწრებით გადახდებით
df = build_schedule(loan_amount, monthly_rate, monthly_payment, start_date, extra_dict)

# შემაჯამებელი მაჩვენებლები
actual_months = len(df)
saved_months = max(0, planned_months - actual_months)
total_extra = df["წინსწრებით გადახდა"].sum()
total_interest = df["პროცენტი"].sum()
total_cost = df["სულ გადახდა"].sum()
planned_total_interest = (monthly_payment * planned_months) - loan_amount
saved_interest = max(0.0, planned_total_interest - total_interest)

# --- შემაჯამებელი ბარათები ---
col1, col2, col3, col4 = st.columns(4)
col1.metric("ყოველთვიური გადახდა", f"{monthly_payment:,.2f} ₾")
col2.metric("ფაქტობრივი ვადა (თვე)", f"{actual_months}", delta=f"-{saved_months} თვე" if saved_months > 0 else None, delta_color="normal")
col3.metric("სულ პროცენტი", f"{total_interest:,.2f} ₾")
col4.metric("დაზოგილი პროცენტი", f"{saved_interest:,.2f} ₾")

col5, col6, col7, col8 = st.columns(4)
col5.metric("გეგმიური ვადა (თვე)", f"{planned_months}")
col6.metric("წინსწრებით გადახდილი", f"{total_extra:,.2f} ₾")
col7.metric("სესხის სრული ღირებულება", f"{total_cost:,.2f} ₾")
col8.metric("საბოლოო გადახდის თარიღი", df["გადახდის თარიღი"].iloc[-1].strftime("%d.%m.%Y") if not df.empty else "-")

st.divider()

# --- ტაბები: ცხრილი და დიაგრამა ---
tab_table, tab_chart = st.tabs(["📋 გადახდის გრაფიკი", "📈 ნაშთის დინამიკა"])

with tab_table:
    st.info("ორჯერ დააწკაპუნეთ სვეტზე **„წინსწრებით გადახდა“**, ჩაწერეთ სასურველი თანხა და დააჭირეთ Enter-ს — ცხრილი ავტომატურად გადაიანგარიშება.")

    edited_df = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        height=550,
        disabled=[
            "№",
            "გადახდის თარიღი",
            "საწყისი ნაშთი",
            "გეგმიური გადახდა",
            "სულ გადახდა",
            "ძირი",
            "პროცენტი",
            "საბოლოო ნაშთი",
        ],
        column_config={
            "№": st.column_config.NumberColumn("№", format="%d", width="small"),
            "გადახდის თარიღი": st.column_config.DateColumn("გადახდის თარიღი", format="DD.MM.YYYY"),
            "საწყისი ნაშთი": st.column_config.NumberColumn("საწყისი ნაშთი", format="%.2f ₾"),
            "გეგმიური გადახდა": st.column_config.NumberColumn("გეგმიური გადახდა", format="%.2f ₾"),
            "წინსწრებით გადახდა": st.column_config.NumberColumn("წინსწრებით გადახდა", min_value=0.0, format="%.2f ₾"),
            "სულ გადახდა": st.column_config.NumberColumn("სულ გადახდა", format="%.2f ₾"),
            "ძირი": st.column_config.NumberColumn("ძირი", format="%.2f ₾"),
            "პროცენტი": st.column_config.NumberColumn("პროცენტი", format="%.2f ₾"),
            "საბოლოო ნაშთი": st.column_config.NumberColumn("საბოლოო ნაშთი", format="%.2f ₾"),
        },
        key="schedule_editor",
    )

    # ვამოწმებთ, შეიცვალა თუ არა წინსწრებით გადახდის სვეტი
    new_extras = {
        int(row["№"]): float(row["წინსწრებით გადახდა"])
        for _, row in edited_df.iterrows()
        if pd.notna(row["წინსწრებით გადახდა"]) and float(row["წინსწრებით გადახდა"]) > 0
    }
    if new_extras != extra_dict:
        st.session_state["extra_payments"] = new_extras
        st.rerun()

    # Excel-ში ჩამოტვირთვის ღილაკი
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="გრაფიკი")
    st.download_button(
        label="📥 გრაფიკის ჩამოტვირთვა (Excel)",
        data=buffer.getvalue(),
        file_name="seskhis_grafiki.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

with tab_chart:
    chart_df = df[["№", "საბოლოო ნაშთი"]].set_index("№")
    st.line_chart(chart_df, y_label="ნაშთი (₾)", x_label="თვე")
