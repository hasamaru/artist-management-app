import os
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, date
import database as db

# ── ページ設定 ────────────────────────────────────────────

st.set_page_config(
    page_title="アーティスト経理管理",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 初期化 ────────────────────────────────────────────────

if "db_initialized" not in st.session_state:
    db.initialize_db()
    st.session_state.db_initialized = True

# ── ユーティリティ ────────────────────────────────────────

def fmt_yen(value: float) -> str:
    return f"¥{value:,.0f}"


def generate_year_month_options(n: int = 18) -> list:
    now = datetime.now()
    options = []
    for i in range(n):
        m = now.month - i
        y = now.year
        while m <= 0:
            m += 12
            y -= 1
        options.append(f"{y}-{m:02d}")
    return options


# ── ダッシュボード ────────────────────────────────────────

def page_dashboard():
    st.title("📊 ダッシュボード")

    stock_info = db.get_total_stock_balance()
    balance = stock_info["balance"]
    accumulated = stock_info["accumulated"]
    used = stock_info["used"]

    # Stock残高 大きく表示
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            label="💰 現在のStock残高",
            value=fmt_yen(balance),
            delta=fmt_yen(accumulated - used) if accumulated != used else None,
        )
    with col2:
        st.metric(label="📈 Stock累計積立額", value=fmt_yen(accumulated))
    with col3:
        st.metric(label="📉 Stock使用総額", value=fmt_yen(used))

    st.divider()

    # 月次サマリー
    st.subheader("📅 月次サマリー")
    monthly = db.get_monthly_summary()
    if monthly.empty:
        st.info("案件データがまだありません。「案件入力」から登録してください。")
    else:
        numeric_cols = ["売上合計", "経費合計", "粗利合計", "Artist分配", "Management分配", "Stock積立", "Tax"]
        display_df = monthly.copy()
        for col in numeric_cols:
            display_df[col] = display_df[col].apply(fmt_yen)
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()

    col_left, col_right = st.columns(2)

    # 担当者別Stock貢献度
    with col_left:
        st.subheader("👥 担当者別 Stock貢献度")
        contrib = db.get_member_stock_contribution()
        if contrib.empty:
            st.info("データがありません。")
        else:
            fig_bar = go.Figure(go.Bar(
                x=contrib["Stock貢献累計"],
                y=contrib["担当者"],
                orientation="h",
                marker_color="#4C9BE8",
                text=[fmt_yen(v) for v in contrib["Stock貢献累計"]],
                textposition="outside",
            ))
            fig_bar.update_layout(
                xaxis_title="Stock貢献額（円）",
                yaxis_title="",
                height=350,
                margin=dict(l=20, r=60, t=20, b=40),
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    # Stock使用内訳
    with col_right:
        st.subheader("🍩 Stock使用内訳")
        breakdown = db.get_stock_usage_breakdown()
        if breakdown.empty:
            st.info("Stock使用データがありません。")
        else:
            fig_pie = go.Figure(go.Pie(
                labels=breakdown["項目"],
                values=breakdown["合計金額"],
                hole=0.4,
                textinfo="label+percent",
            ))
            fig_pie.update_layout(
                height=350,
                margin=dict(l=20, r=20, t=20, b=20),
            )
            st.plotly_chart(fig_pie, use_container_width=True)


# ── 案件入力 ─────────────────────────────────────────────

def page_project_input():
    st.title("📝 案件入力（売上・経費）")

    members_df = db.get_all_members(active_only=True)
    if members_df.empty:
        st.error("担当者が登録されていません。「担当者管理」から追加してください。")
        return

    member_options = dict(zip(members_df["name"], members_df["id"]))
    ym_options = generate_year_month_options()

    with st.form("project_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            year_month = st.selectbox("年月", ym_options, index=0)
            member_name = st.selectbox("担当者", list(member_options.keys()))
        with col2:
            project_name = st.text_input("案件名 / 摘要", placeholder="例: ○○アーティスト MV制作")
            revenue = st.number_input("売上金額（円）", min_value=0, step=10000, value=0)
            expense = st.number_input("経費金額（円）", min_value=0, step=1000, value=0)

        submitted = st.form_submit_button("登録する", type="primary", use_container_width=True)

    # プレビュー（フォーム外）
    if revenue > 0 or expense > 0:
        gross = revenue - expense
        dist = db.calculate_distribution(gross)
        st.subheader("📊 分配額プレビュー")
        preview_cols = st.columns(5)
        labels = ["粗利", "Artist (25%)", "Management (20%)", "Stock (30%)", "Tax (25%)"]
        values = [gross, dist["dist_artist"], dist["dist_management"], dist["dist_stock"], dist["dist_tax"]]
        colors = ["#2ECC71", "#3498DB", "#9B59B6", "#E67E22", "#E74C3C"]
        for i, (label, value, color) in enumerate(zip(labels, values, colors)):
            with preview_cols[i]:
                st.markdown(
                    f"<div style='text-align:center;padding:10px;border-radius:8px;background:{color}22;border:1px solid {color}'>"
                    f"<div style='font-size:0.8em;color:{color};font-weight:bold'>{label}</div>"
                    f"<div style='font-size:1.2em;font-weight:bold'>{fmt_yen(value)}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    if submitted:
        if not project_name.strip():
            st.error("案件名を入力してください。")
        elif revenue < expense:
            st.warning("経費が売上を上回っています。粗利がマイナスになります。よろしいですか？")
            db.add_project(year_month, member_options[member_name], project_name.strip(), revenue, expense)
            st.success(f"「{project_name}」を登録しました。")
            st.rerun()
        else:
            db.add_project(year_month, member_options[member_name], project_name.strip(), revenue, expense)
            st.success(f"「{project_name}」を登録しました。")
            st.rerun()


# ── Stock使用入力 ─────────────────────────────────────────

def page_stock_usage_input():
    st.title("💸 Stock使用入力（共益費）")

    current_balance = db.get_total_stock_balance()["balance"]
    st.metric("現在のStock残高", fmt_yen(current_balance))
    st.divider()

    with st.form("stock_usage_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            usage_date = st.date_input("支払日", value=date.today())
            item_preset = st.selectbox(
                "項目（プリセット）",
                db.PRESET_STOCK_ITEMS,
            )
        with col2:
            item_custom = st.text_input(
                "項目名（自由入力）",
                placeholder="プリセット以外の場合はここに入力",
                help="入力した場合はこちらが優先されます",
            )
            amount = st.number_input("金額（円）", min_value=0, step=1000, value=0)

        submitted = st.form_submit_button("登録する", type="primary", use_container_width=True)

    if submitted:
        item_name = item_custom.strip() if item_custom.strip() else item_preset
        if amount <= 0:
            st.error("金額を入力してください。")
        else:
            db.add_stock_usage(str(usage_date), item_name, amount)
            new_balance = db.get_total_stock_balance()["balance"]
            st.success(f"「{item_name}」 {fmt_yen(amount)} を登録しました。残高: {fmt_yen(new_balance)}")
            st.rerun()

    # 最近の使用履歴
    st.subheader("📋 最近のStock使用履歴")
    usages = db.get_stock_usages()
    if usages.empty:
        st.info("使用記録がありません。")
    else:
        display = usages[["usage_date", "item_name", "amount"]].head(10).copy()
        display.columns = ["支払日", "項目", "金額"]
        display["金額"] = display["金額"].apply(fmt_yen)
        st.dataframe(display, use_container_width=True, hide_index=True)


# ── データ一覧・編集 ─────────────────────────────────────

def page_data_list():
    st.title("📋 データ一覧・編集")

    tab1, tab2 = st.tabs(["案件データ", "Stock使用データ"])

    # ── Tab1: 案件データ ──
    with tab1:
        st.subheader("案件データ")

        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            ym_options = ["すべて"] + generate_year_month_options()
            filter_ym = st.selectbox("年月フィルタ", ym_options, key="filter_ym")
        with col_f2:
            members_df = db.get_all_members(active_only=False)
            member_options = {"すべて": None}
            member_options.update(dict(zip(members_df["name"], members_df["id"])))
            filter_member = st.selectbox("担当者フィルタ", list(member_options.keys()), key="filter_member")

        ym_arg = None if filter_ym == "すべて" else filter_ym
        mid_arg = member_options.get(filter_member)
        projects = db.get_projects(year_month=ym_arg, member_id=mid_arg)

        if projects.empty:
            st.info("該当する案件データがありません。")
        else:
            display_cols = {
                "id": "ID", "year_month": "年月", "member_name": "担当者",
                "project_name": "案件名", "revenue": "売上",
                "expense": "経費", "gross_profit": "粗利",
                "dist_artist": "Artist", "dist_management": "Management",
                "dist_stock": "Stock", "dist_tax": "Tax",
            }
            disp = projects[list(display_cols.keys())].rename(columns=display_cols).copy()
            for col in ["売上", "経費", "粗利", "Artist", "Management", "Stock", "Tax"]:
                disp[col] = disp[col].apply(fmt_yen)
            st.dataframe(disp, use_container_width=True, hide_index=True)

            # 編集・削除
            st.markdown("---")
            col_e1, col_e2 = st.columns(2)
            with col_e1:
                st.markdown("**案件を編集**")
                edit_id = st.number_input("編集する案件ID", min_value=1, step=1, key="edit_proj_id")
                target = projects[projects["id"] == edit_id]
                if not target.empty:
                    row = target.iloc[0]
                    active_members = db.get_all_members(active_only=True)
                    member_map = dict(zip(active_members["name"], active_members["id"]))
                    with st.form("edit_project_form"):
                        e_ym = st.selectbox("年月", generate_year_month_options(),
                                            index=generate_year_month_options().index(row["year_month"])
                                            if row["year_month"] in generate_year_month_options() else 0)
                        e_member = st.selectbox("担当者", list(member_map.keys()),
                                                index=list(member_map.keys()).index(row["member_name"])
                                                if row["member_name"] in member_map else 0)
                        e_name = st.text_input("案件名", value=row["project_name"])
                        e_rev = st.number_input("売上金額", min_value=0, step=10000, value=int(row["revenue"]))
                        e_exp = st.number_input("経費金額", min_value=0, step=1000, value=int(row["expense"]))
                        if st.form_submit_button("更新する", type="primary"):
                            db.update_project(edit_id, e_ym, member_map[e_member], e_name, e_rev, e_exp)
                            st.success("更新しました。")
                            st.rerun()

            with col_e2:
                st.markdown("**案件を削除**")
                del_id = st.number_input("削除する案件ID", min_value=1, step=1, key="del_proj_id")
                target_del = projects[projects["id"] == del_id]
                if not target_del.empty:
                    row_del = target_del.iloc[0]
                    st.write(f"対象: {row_del['year_month']} / {row_del['member_name']} / {row_del['project_name']}")
                    if st.button("削除する", type="secondary", key="del_proj_btn"):
                        db.delete_project(del_id)
                        st.success("削除しました。")
                        st.rerun()

    # ── Tab2: Stock使用データ ──
    with tab2:
        st.subheader("Stock使用データ")
        usages = db.get_stock_usages()

        if usages.empty:
            st.info("Stock使用データがありません。")
        else:
            disp2 = usages[["id", "usage_date", "item_name", "amount"]].copy()
            disp2.columns = ["ID", "支払日", "項目", "金額"]
            disp2["金額"] = disp2["金額"].apply(fmt_yen)
            st.dataframe(disp2, use_container_width=True, hide_index=True)

            st.markdown("---")
            col_u1, col_u2 = st.columns(2)
            with col_u1:
                st.markdown("**Stock使用記録を編集**")
                edit_uid = st.number_input("編集するID", min_value=1, step=1, key="edit_usage_id")
                utarget = usages[usages["id"] == edit_uid]
                if not utarget.empty:
                    urow = utarget.iloc[0]
                    with st.form("edit_usage_form"):
                        eu_date = st.date_input("支払日", value=datetime.strptime(urow["usage_date"], "%Y-%m-%d").date())
                        eu_item = st.text_input("項目名", value=urow["item_name"])
                        eu_amt = st.number_input("金額", min_value=0, step=1000, value=int(urow["amount"]))
                        if st.form_submit_button("更新する", type="primary"):
                            db.update_stock_usage(edit_uid, str(eu_date), eu_item, eu_amt)
                            st.success("更新しました。")
                            st.rerun()

            with col_u2:
                st.markdown("**Stock使用記録を削除**")
                del_uid = st.number_input("削除するID", min_value=1, step=1, key="del_usage_id")
                utarget_del = usages[usages["id"] == del_uid]
                if not utarget_del.empty:
                    urow_del = utarget_del.iloc[0]
                    st.write(f"対象: {urow_del['usage_date']} / {urow_del['item_name']} / {fmt_yen(urow_del['amount'])}")
                    if st.button("削除する", type="secondary", key="del_usage_btn"):
                        db.delete_stock_usage(del_uid)
                        st.success("削除しました。")
                        st.rerun()


# ── 担当者管理（管理者） ──────────────────────────────────

def page_member_management():
    st.title("⚙️ 担当者管理")

    if not st.session_state.get("is_admin", False):
        st.info("このページは管理者専用です。パスワードを入力してください。")
        with st.form("admin_login"):
            pwd = st.text_input("管理者パスワード", type="password")
            if st.form_submit_button("ログイン"):
                admin_pwd = os.getenv("ADMIN_PASSWORD", "admin1234")
                if pwd == admin_pwd:
                    st.session_state.is_admin = True
                    st.rerun()
                else:
                    st.error("パスワードが違います。")
        return

    st.success("管理者としてログイン中")
    if st.button("ログアウト", key="admin_logout"):
        st.session_state.is_admin = False
        st.rerun()

    st.divider()

    # 担当者追加
    st.subheader("担当者を追加")
    with st.form("add_member_form", clear_on_submit=True):
        new_name = st.text_input("担当者名", placeholder="例: 山田花子")
        if st.form_submit_button("追加する", type="primary"):
            if not new_name.strip():
                st.error("名前を入力してください。")
            else:
                ok = db.add_member(new_name.strip())
                if ok:
                    st.success(f"「{new_name.strip()}」を追加しました。")
                    st.rerun()
                else:
                    st.error("同名の担当者が既に存在します。")

    st.divider()

    # 担当者一覧
    st.subheader("担当者一覧")
    all_members = db.get_all_members(active_only=False)

    if all_members.empty:
        st.info("担当者が登録されていません。")
    else:
        for _, row in all_members.iterrows():
            col_name, col_status, col_edit, col_toggle = st.columns([3, 1, 2, 2])
            with col_name:
                st.write(row["name"])
            with col_status:
                if row["is_active"]:
                    st.success("有効")
                else:
                    st.error("無効")
            with col_edit:
                with st.popover("名前を変更"):
                    with st.form(f"edit_member_{row['id']}"):
                        new_n = st.text_input("新しい名前", value=row["name"], key=f"name_{row['id']}")
                        if st.form_submit_button("更新"):
                            ok = db.update_member(row["id"], new_n.strip())
                            if ok:
                                st.success("更新しました。")
                                st.rerun()
                            else:
                                st.error("同名が既に存在します。")
            with col_toggle:
                if row["is_active"]:
                    if st.button("無効化", key=f"deact_{row['id']}", type="secondary"):
                        db.deactivate_member(row["id"])
                        st.rerun()
                else:
                    if st.button("有効化", key=f"react_{row['id']}", type="primary"):
                        db.reactivate_member(row["id"])
                        st.rerun()


# ── サイドバー & ルーティング ─────────────────────────────

def main():
    with st.sidebar:
        st.markdown("# 🎵 アーティスト経理管理")
        st.markdown("---")
        page = st.radio(
            "メニュー",
            options=[
                "📊 ダッシュボード",
                "📝 案件入力",
                "💸 Stock使用入力",
                "📋 データ一覧・編集",
                "⚙️ 担当者管理",
            ],
            label_visibility="collapsed",
        )
        st.markdown("---")
        # Stock残高をサイドバーにも表示
        stock_info = db.get_total_stock_balance()
        st.metric("Stock残高", fmt_yen(stock_info["balance"]))

    if page == "📊 ダッシュボード":
        page_dashboard()
    elif page == "📝 案件入力":
        page_project_input()
    elif page == "💸 Stock使用入力":
        page_stock_usage_input()
    elif page == "📋 データ一覧・編集":
        page_data_list()
    elif page == "⚙️ 担当者管理":
        page_member_management()


if __name__ == "__main__":
    main()
