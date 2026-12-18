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

# --- კომპაქტური ვიზუალური სტილი ---
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 1.5rem;
            max-width: 1400px;
        }
        h1 {
            font-size: 1.65rem !important;
            margin-bottom: 0.2rem !important;
            color: #1f4e78;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.65rem;
            margin: 0.6rem 0 0.85rem 0;
        }
        .kpi-card {
            background: #f7f9fc;
            border: 1px solid #d5dfef;
            border-left: 4px solid #1f4e78;
            border-radius: 8px;
            padding: 0.6rem 0.8rem;
        }
        .kpi-card.green {
            border-left-color: #2e7d32;
            background: #f3faf4;
        }
        .kpi-label {
            font-size: 0.76rem;
            color: #52606d;
            margin-bottom: 0.15rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .kpi-value {
            font-size: 1.15rem;
            font-weight: 700;
            color: #102a43;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.74rem;
            color: #2e7d32;
            margin-top: 0.1rem;
        }
        @media (max-width: 900px) {
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🏦 საბანკო სესხის კალკულატორი")

# --- გვერდითი პანელი ---
with st.sidebar:
    st.header("სესხის პარამეტრები")
    loan_amount = st.number_input(
        "სესხის მოცულობა (₾)",
        min_value=100.0,
        value=10000.0,
        step=500.0,
        format="%.2f",
    )
    annual_rate = st.number_input(
        "წლიური პროცენტი (%)",
        min_value=0.0,
        max_value=100.0,
        value=10.0,
        step=0.25,
        format="%.2f",
    )
    years = st.number_input(
        "სესხის პერიოდი (წელი)",
        min_value=0.5,
        max_value=40.0,
        value=4.0,
        step=0.5,
        format="%.1f",
    )
    life_insurance_pct = st.number_input(
        "სიცოცხლის დაზღვევა (%)",
        min_value=0.0,
        max_value=20.0,
        value=0.0,
        step=0.05,
        format="%.2f",
        help="ყოველთვიური დაზღვევის % ძირი + პროცენტის თანხაზე",
    )
    start_date = st.date_input(
        "საწყისი თარიღი",
        value=datetime.date(2026, 12, 18),
    )

    if st.button("წინსწრებით გადახდების გასუფთავება", use_container_width=True):
        st.session_state["extra_payments"] = {}
        st.rerun()

# --- გამოთვლები ---
monthly_rate = (annual_rate / 100.0) / 12.0
insurance_rate = life_insurance_pct / 100.0
planned_months = int(round(years * 12))

if monthly_rate > 0:
    monthly_payment = (
        loan_amount
        * (monthly_rate * (1 + monthly_rate) ** planned_months)
        / ((1 + monthly_rate) ** planned_months - 1)
    )
else:
    monthly_payment = loan_amount / planned_months

if "extra_payments" not in st.session_state:
    st.session_state["extra_payments"] = {}

extra_dict = st.session_state["extra_payments"]


def build_schedule(principal, m_rate, m_payment, s_date, extras, ins_rate):
    rows = []
    balance = principal
    month = 1
    max_limit = 600
    clamped_months = []

    while balance > 0.005 and month <= max_limit:
        pay_date = s_date + relativedelta(months=month)
        interest = round(balance * m_rate, 2)
        scheduled = min(m_payment, balance + interest)
        scheduled_principal = max(0.0, scheduled - interest)

        # მაქსიმალური დასაშვები წინსწრებით გადახდა ამ სტრიქონზე
        max_extra = round(max(0.0, balance - scheduled_principal), 2)
        raw_extra = float(extras.get(month, 0.0) or 0.0)

        if raw_extra > max_extra:
            clamped_months.append((month, raw_extra, max_extra))
            extra = max_extra
        else:
            extra = max(0.0, raw_extra)

        debt_payment = min(scheduled + extra, balance + interest)
        principal_paid = debt_payment - interest
        ending_balance = max(0.0, balance - principal_paid)

        # სიცოცხლის დაზღვევა ძირი + პროცენტის %
        insurance = round((principal_paid + interest) * ins_rate, 2)
        total_payment = debt_payment + insurance

        rows.append(
            {
                "№": month,
                "გადახდის თარიღი": pay_date,
                "საწყისი ნაშთი": round(balance, 2),
                "გეგმიური გადახდა": round(scheduled, 2),
                "წინსწრებით გადახდა": round(extra, 2),
                "ძირი": round(principal_paid, 2),
                "პროცენტი": round(interest, 2),
                "დაზღვევა": insurance,
                "სულ გადახდა": round(total_payment, 2),
                "საბოლოო ნაშთი": round(ending_balance, 2),
            }
        )
        balance = ending_balance
        month += 1

    return pd.DataFrame(rows), clamped_months


df, clamped_months = build_schedule(
    loan_amount, monthly_rate, monthly_payment, start_date, extra_dict, insurance_rate
)
base_df, _ = build_schedule(
    loan_amount, monthly_rate, monthly_payment, start_date, {}, insurance_rate
)

actual_months = len(df)
saved_months = max(0, planned_months - actual_months)
total_extra = df["წინსწრებით გადახდა"].sum() if not df.empty else 0.0
total_interest = df["პროცენტი"].sum() if not df.empty else 0.0
total_insurance = df["დაზღვევა"].sum() if not df.empty else 0.0
total_cost = df["სულ გადახდა"].sum() if not df.empty else 0.0
base_interest = base_df["პროცენტი"].sum() if not base_df.empty else 0.0
saved_interest = max(0.0, base_interest - total_interest)
end_date_str = df["გადახდის თარიღი"].iloc[-1].strftime("%d.%m.%Y") if not df.empty else "-"

# --- კომპაქტური KPI ბარათები ---
saved_sub = f"-{saved_months} თვე" if saved_months > 0 else "უცვლელი"
saved_cls = "kpi-card green" if saved_interest > 0 else "kpi-card"

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">ყოველთვიური (ძირი+%)</div>
            <div class="kpi-value">{monthly_payment:,.2f} ₾</div>
            <div class="kpi-sub" style="color:#52606d;">გეგმა: {planned_months} თვე</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">ფაქტობრივი ვადა</div>
            <div class="kpi-value">{actual_months} თვე</div>
            <div class="kpi-sub">{saved_sub}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">სულ პროცენტი / დაზღვევა</div>
            <div class="kpi-value">{total_interest:,.2f} ₾</div>
            <div class="kpi-sub" style="color:#52606d;">დაზღვევა: {total_insurance:,.2f} ₾ · სულ: {total_cost:,.2f} ₾</div>
        </div>
        <div class="{saved_cls}">
            <div class="kpi-label">დაზოგილი პროცენტი</div>
            <div class="kpi-value">{saved_interest:,.2f} ₾</div>
            <div class="kpi-sub">წინსწრებით: {total_extra:,.2f} ₾</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if clamped_months:
    months_txt = ", ".join(f"№{m} (მაქს. {mx:,.2f} ₾)" for m, _, mx in clamped_months)
    st.warning(f"წინსწრებით გადახდა შეზღუდულია დარჩენილი ძირის ლიმიტით: {months_txt}")

# --- ტაბები ---
tab_table, tab_chart = st.tabs(["📋 გრაფიკი", "📈 ნაშთის დინამიკა"])

with tab_table:
    c_info, c_dl = st.columns([4, 1.2])
    with c_info:
        st.caption(
            f"საბოლოო თარიღი: **{end_date_str}** · ორჯერ დააწკაპუნეთ **„წინსწრებით“** სვეტზე და დააჭირეთ Enter-ს."
        )
    with c_dl:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="გრაფიკი")
        st.download_button(
            label="📥 Excel",
            data=buffer.getvalue(),
            file_name="seskhis_grafiki.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    edited_df = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        height=470,
        disabled=[
            "№",
            "გადახდის თარიღი",
            "საწყისი ნაშთი",
            "გეგმიური გადახდა",
            "ძირი",
            "პროცენტი",
            "დაზღვევა",
            "სულ გადახდა",
            "საბოლოო ნაშთი",
        ],
        column_config={
            "№": st.column_config.NumberColumn("№", format="%d", width="small"),
            "გადახდის თარიღი": st.column_config.DateColumn("თარიღი", format="DD.MM.YYYY"),
            "საწყისი ნაშთი": st.column_config.NumberColumn("საწყისი ნაშთი", format="%.2f ₾"),
            "გეგმიური გადახდა": st.column_config.NumberColumn("გეგმიური", format="%.2f ₾"),
            "წინსწრებით გადახდა": st.column_config.NumberColumn("წინსწრებით", min_value=0.0, format="%.2f ₾"),
            "ძირი": st.column_config.NumberColumn("ძირი", format="%.2f ₾"),
            "პროცენტი": st.column_config.NumberColumn("პროცენტი", format="%.2f ₾"),
            "დაზღვევა": st.column_config.NumberColumn("დაზღვევა", format="%.2f ₾"),
            "სულ გადახდა": st.column_config.NumberColumn("სულ გადახდა", format="%.2f ₾"),
            "საბოლოო ნაშთი": st.column_config.NumberColumn("საბოლოო ნაშთი", format="%.2f ₾"),
        },
        key="schedule_editor",
    )

    new_extras = {
        int(row["№"]): float(row["წინსწრებით გადახდა"])
        for _, row in edited_df.iterrows()
        if pd.notna(row["წინსწრებით გადახდა"]) and float(row["წინსწრებით გადახდა"]) > 0
    }
    if new_extras != extra_dict:
        st.session_state["extra_payments"] = new_extras
        st.rerun()

with tab_chart:
    chart_df = df[["№", "საბოლოო ნაშთი"]].set_index("№")
    st.line_chart(chart_df, height=380, y_label="ნაშთი (₾)", x_label="თვე")
