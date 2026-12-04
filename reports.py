"""PDF receipt generation (ReportLab)."""
from io import BytesIO
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas


def payment_receipt(payment, member_name, gym_name="FitZone Gym"):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A5)
    w, h = A5
    c.setFont("Helvetica-Bold", 18); c.drawCentredString(w / 2, h - 50, gym_name)
    c.setFont("Helvetica", 12); c.drawCentredString(w / 2, h - 70, "Payment Receipt")
    y = h - 120
    for label, val in [("Receipt No", payment["id"]), ("Member", member_name),
                       ("Amount", f"Rs {payment['amount']:,.2f}"), ("Method", payment["method"]),
                       ("Paid on", payment["paid_on"]),
                       ("Valid", f"{payment['period_start']} to {payment['period_end']}")]:
        c.drawString(40, y, f"{label}:"); c.drawString(140, y, str(val)); y -= 24
    c.drawCentredString(w / 2, 50, "Thank you for training with us!")
    c.save()
    return buf.getvalue()
