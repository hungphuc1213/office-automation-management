"""Sổ cái tài chính của công ty giả lập: quỹ lương và ngân sách chi phí theo tháng.

- Quỹ lương = ngân sách tháng − lương đang trả (nhân sự hiện có) − các vị trí tuyển mới đã ghi sổ.
- Mỗi lần Finance Agent ghi "Ngân sách tuyển dụng" (sau khi được duyệt) → trừ quỹ lương.
- Mỗi hoá đơn ghi "Sổ chi phí" → cộng vào chi phí đã dùng của loại tương ứng (không ghi trùng 1 hoá đơn).
Số liệu nền lấy từ demo_data (giả lập). Owner chỉnh ngân sách quỹ lương trong Cài đặt.
"""
from . import db, demo_data as D
from .clock import clock


def salary_budget() -> float:
    return float(db.get_setting("salary_budget") or D.SALARY_FUND["monthly_budget_million"])


def salary_state() -> dict:
    hires = db.q("SELECT category AS position, amount, task_id, created_at FROM ledger WHERE account = 'salary' ORDER BY id")
    base = float(D.SALARY_FUND["committed_million"])
    new = sum(h["amount"] for h in hires)
    budget = salary_budget()
    return {"budget_million": budget, "payroll_existing_million": base, "headcount_existing": D.SALARY_FUND["headcount"],
            "new_hires": hires, "new_hires_million": round(new, 2), "committed_million": round(base + new, 2),
            "remaining_million": round(budget - base - new, 2)}


def commit_hire(position: str, amount_million: float, task_id: str) -> dict:
    db.insert("ledger", {"account": "salary", "category": position, "amount": float(amount_million),
                         "note": f"Tuyển {position}: {amount_million} triệu/tháng", "ref": None, "task_id": task_id, "created_at": clock.now()})
    return salary_state()


def expense_state() -> list[dict]:
    spent = {r["category"]: r["s"] for r in db.q("SELECT category, SUM(amount) AS s FROM ledger WHERE account = 'expense' GROUP BY category")}
    out = []
    for cat, budget in D.EXPENSE_BUDGET_MONTH.items():
        s = float(spent.get(cat) or 0)
        out.append({"category": cat, "budget_k": budget, "spent_k": s, "remaining_k": budget - s, "over": s > budget})
    return out


def commit_expense(category: str, amount_k: float, invoice: str, task_id: str) -> bool:
    if invoice and db.one("SELECT id FROM ledger WHERE account = 'expense' AND ref = ?", (invoice,)):
        return False  # đã ghi hoá đơn này rồi
    db.insert("ledger", {"account": "expense", "category": category, "amount": float(amount_k), "note": f"Hoá đơn {invoice}",
                         "ref": invoice, "task_id": task_id, "created_at": clock.now()})
    return True


def company_state() -> dict:
    return {"salary": salary_state(), "expenses": expense_state()}
