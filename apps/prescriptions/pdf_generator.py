from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, Image as RLImage
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate
from io import BytesIO
import os


# ── Teal palette ────────────────────────────────────────────────────────────
TEAL_DARK   = colors.HexColor('#0f766e')   # header bg
TEAL_MID    = colors.HexColor('#14b8a6')   # accents / borders
TEAL_LIGHT  = colors.HexColor('#e6fffa')   # row bg light
TEAL_HEADER = colors.HexColor('#134e4a')   # table header

WHITE       = colors.white
GRAY_900    = colors.HexColor('#111827')
GRAY_700    = colors.HexColor('#374151')
GRAY_500    = colors.HexColor('#6b7280')
GRAY_200    = colors.HexColor('#e5e7eb')
GRAY_100    = colors.HexColor('#f3f4f6')
AMBER_BG    = colors.HexColor('#fffbeb')
AMBER_BOR   = colors.HexColor('#fcd34d')
GREEN_BG    = colors.HexColor('#f0fdf4')
GREEN_BOR   = colors.HexColor('#86efac')
BLUE_BG     = colors.HexColor('#eff6ff')
BLUE_BOR    = colors.HexColor('#bfdbfe')

PAGE_W, PAGE_H = A4
LM = RM = 18 * mm
TM = BM = 15 * mm
BODY_W = PAGE_W - LM - RM


# ── Page canvas decorator (header band + footer) ─────────────────────────────
def _draw_page_chrome(canv, doc):
    canv.saveState()

    # ── top teal header band ────────────────────────────────────────
    BAND_H = 26 * mm
    canv.setFillColor(TEAL_DARK)
    canv.roundRect(LM, PAGE_H - TM - BAND_H,
                   BODY_W, BAND_H, 4, fill=1, stroke=0)

    # medical cross  (two overlapping white rectangles)
    cx = LM + 14 * mm
    cy = PAGE_H - TM - BAND_H / 2
    arm_long = 9 * mm
    arm_short = 3.5 * mm
    canv.setFillColor(WHITE)
    # vertical arm
    canv.rect(cx - arm_short / 2, cy - arm_long / 2,
              arm_short, arm_long, fill=1, stroke=0)
    # horizontal arm
    canv.rect(cx - arm_long / 2, cy - arm_short / 2,
              arm_long, arm_short, fill=1, stroke=0)

    # platform name
    canv.setFillColor(WHITE)
    canv.setFont('Helvetica-Bold', 15)
    canv.drawString(cx + 7 * mm, cy + 2.5 * mm,
                    'Healthcare Platform')
    canv.setFont('Helvetica', 8)
    canv.setFillColor(colors.HexColor('#99f6e4'))
    canv.drawString(cx + 7 * mm, cy - 4.5 * mm,
                    'MEDICAL PRESCRIPTION RECORD')

    # RX-ID badge (top-right)
    rx_id = f'RX-{doc.prescription_id:04d}'
    badge_w = 30 * mm
    badge_x = PAGE_W - RM - badge_w
    badge_y = PAGE_H - TM - BAND_H + 3 * mm
    canv.setFillColor(colors.HexColor('#ffffff26'))  # semi-transparent
    canv.roundRect(badge_x, badge_y, badge_w, 20 * mm, 3, fill=1, stroke=0)
    canv.setFillColor(colors.HexColor('#99f6e4'))
    canv.setFont('Helvetica', 7)
    canv.drawCentredString(badge_x + badge_w / 2,
                           badge_y + 13 * mm, 'PRESCRIPTION ID')
    canv.setFillColor(WHITE)
    canv.setFont('Helvetica-Bold', 12)
    canv.drawCentredString(badge_x + badge_w / 2,
                           badge_y + 5.5 * mm, rx_id)

    # ── thin teal rule just below band ─────────────────────────────
    rule_y = PAGE_H - TM - BAND_H - 1.5 * mm
    canv.setStrokeColor(TEAL_MID)
    canv.setLineWidth(0.8)
    canv.line(LM, rule_y, PAGE_W - RM, rule_y)

    # ── footer ──────────────────────────────────────────────────────
    footer_y = BM - 2 * mm
    canv.setStrokeColor(TEAL_MID)
    canv.setLineWidth(0.6)
    canv.line(LM, footer_y + 6 * mm, PAGE_W - RM, footer_y + 6 * mm)

    canv.setFillColor(GRAY_500)
    canv.setFont('Helvetica', 7)
    date_str = doc.rx_date
    canv.drawString(LM, footer_y + 2.5 * mm,
                    f'Generated: {date_str}  |  {rx_id}  |  Healthcare Platform')
    canv.setFont('Helvetica', 6.5)
    canv.drawRightString(
        PAGE_W - RM, footer_y + 2.5 * mm,
        f'Page {doc.page}  |  Confidential Medical Record'
    )

    canv.restoreState()


# ── Custom doc that exposes prescription_id / rx_date / page ─────────────────
class RxDocTemplate(BaseDocTemplate):
    def __init__(self, buffer, prescription_id, rx_date, **kwargs):
        super().__init__(buffer, **kwargs)
        self.prescription_id = prescription_id
        self.rx_date         = rx_date
        self.page            = 0

        HEADER_BAND = 26 * mm
        FOOTER_H    = 10 * mm
        frame = Frame(
            LM,
            BM + FOOTER_H,
            BODY_W,
            PAGE_H - TM - HEADER_BAND - 6 * mm - BM - FOOTER_H,
            id='main',
            leftPadding=0, rightPadding=0,
            topPadding=4 * mm, bottomPadding=0,
        )
        template = PageTemplate(id='rx', frames=[frame],
                                onPage=_draw_page_chrome)
        self.addPageTemplates([template])

    def handle_pageBegin(self):
        self.page += 1
        super().handle_pageBegin()


# ── Style factory ─────────────────────────────────────────────────────────────
def _styles():
    base = getSampleStyleSheet()

    def P(name, **kw):
        kw.setdefault('parent', base['Normal'])
        return ParagraphStyle(name, **kw)

    return {
        'section': P('sec',
            fontSize=8, fontName='Helvetica-Bold',
            textColor=TEAL_DARK,
            spaceBefore=5, spaceAfter=3,
            borderPad=0,
        ),
        'normal':  P('nor',
            fontSize=9, fontName='Helvetica',
            textColor=GRAY_700, spaceAfter=2,
        ),
        'bold':    P('bld',
            fontSize=9, fontName='Helvetica-Bold',
            textColor=GRAY_900,
        ),
        'small':   P('sml',
            fontSize=8, fontName='Helvetica',
            textColor=GRAY_500,
        ),
        'right':   P('rgt',
            fontSize=8, fontName='Helvetica',
            textColor=GRAY_700, alignment=TA_RIGHT,
        ),
        'center':  P('cnt',
            fontSize=8, fontName='Helvetica',
            textColor=GRAY_500, alignment=TA_CENTER,
        ),
        'footer':  P('ftr',
            fontSize=7, fontName='Helvetica',
            textColor=GRAY_500, alignment=TA_CENTER,
        ),
    }


# ── Helper: section label ─────────────────────────────────────────────────────
def _sec_label(text, s):
    return Paragraph(
        f'<font color="#0f766e"><b>{text}</b></font>', s['section']
    )


# ── Main generator ────────────────────────────────────────────────────────────
def generate_prescription_pdf(prescription):
    buffer = BytesIO()
    rx_date = prescription.created_at.strftime('%d %B %Y')

    doc = RxDocTemplate(
        buffer,
        prescription_id=prescription.id,
        rx_date=rx_date,
        pagesize=A4,
        rightMargin=RM,
        leftMargin=LM,
        topMargin=TM,
        bottomMargin=BM,
    )

    s    = _styles()
    elms = []

    # ── Date row ────────────────────────────────────────────────────
    date_data = [[
        Paragraph(
            f'<font color="#0f766e"><b>Date:</b></font>'
            f' <font color="#374151">{rx_date}</font>', s['normal']
        ),
        Paragraph(
            f'<font color="#6b7280">Prescription valid as of date issued</font>',
            s['right']
        ),
    ]]
    date_tbl = Table(date_data, colWidths=[BODY_W * 0.5, BODY_W * 0.5])
    date_tbl.setStyle(TableStyle([
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING',    (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    elms.append(date_tbl)
    elms.append(Spacer(1, 4 * mm))

    # ── Doctor / Patient block ───────────────────────────────────────
    doctor  = prescription.doctor
    patient = prescription.patient

    hospital_name = doctor.hospital.hospital_name if doctor.hospital else 'N/A'
    hospital_addr = ''
    if doctor.hospital:
        h = doctor.hospital
        hospital_addr = f'{h.city}, {h.state} — {h.pincode}'

    def _info_table(rows):
        tbl = Table([[Paragraph(r[0], r[1])] for r in rows],
                    colWidths=[BODY_W / 2 - 4 * mm])
        tbl.setStyle(TableStyle([
            ('TOPPADDING',    (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('LEFTPADDING',   (0,0), (-1,-1), 0),
            ('RIGHTPADDING',  (0,0), (-1,-1), 0),
        ]))
        return tbl

    doc_rows = [
        (_sec_label('DOCTOR INFORMATION', s), s['section']),
    ]
    dr_inner = [
        [_sec_label('DOCTOR INFORMATION', s)],
        [Paragraph(f'Dr. {doctor.user.full_name}', s['bold'])],
        [Paragraph(doctor.specialization, s['normal'])],
        [Paragraph(doctor.qualification,  s['small'])],
        [Paragraph(f'Reg. No: {doctor.license_number}', s['small'])],
        [Paragraph(f'Phone: {doctor.user.phone_number or "N/A"}', s['small'])],
        [Paragraph(hospital_name,  s['small'])],
        [Paragraph(hospital_addr,  s['small'])],
    ]
    pt_inner = [
        [_sec_label('PATIENT INFORMATION', s)],
        [Paragraph(patient.full_name, s['bold'])],
        [Paragraph(f'Email: {patient.email}', s['small'])],
        [Paragraph(f'Phone: {patient.phone_number or "N/A"}', s['small'])],
        [Paragraph(f'Date of Prescription: {rx_date}', s['small'])],
        [Paragraph(
            f'Follow-up: '
            + (prescription.follow_up_date.strftime('%d %b %Y')
               if prescription.follow_up_date else 'Not scheduled'),
            s['small']
        )],
    ]

    dr_tbl = Table(dr_inner, colWidths=[BODY_W / 2 - 4 * mm])
    dr_tbl.setStyle(TableStyle([
        ('TOPPADDING',    (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('LEFTPADDING',   (0,0), (-1,-1), 0),
        ('RIGHTPADDING',  (0,0), (-1,-1), 0),
    ]))

    pt_tbl = Table(pt_inner, colWidths=[BODY_W / 2 - 4 * mm])
    pt_tbl.setStyle(TableStyle([
        ('TOPPADDING',    (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('LEFTPADDING',   (0,0), (-1,-1), 0),
        ('RIGHTPADDING',  (0,0), (-1,-1), 0),
    ]))

    info_data = [[dr_tbl, pt_tbl]]
    info_tbl  = Table(info_data,
                      colWidths=[BODY_W / 2, BODY_W / 2])
    info_tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (0,0), BLUE_BG),
        ('BACKGROUND',    (1,0), (1,0), GREEN_BG),
        ('BOX',           (0,0), (0,0), 0.5, BLUE_BOR),
        ('BOX',           (1,0), (1,0), 0.5, GREEN_BOR),
        ('LINEAFTER',     (0,0), (0,0), 0.5, GRAY_200),
        ('VALIGN',        (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING',    (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,-1), 7),
        ('LEFTPADDING',   (0,0), (-1,-1), 9),
        ('RIGHTPADDING',  (0,0), (-1,-1), 9),
    ]))
    elms.append(info_tbl)
    elms.append(Spacer(1, 4 * mm))

    # ── Diagnosis ────────────────────────────────────────────────────
    elms.append(_sec_label('DIAGNOSIS', s))
    diag_tbl = Table(
        [[Paragraph(prescription.diagnosis, s['normal'])]],
        colWidths=[BODY_W]
    )
    diag_tbl.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,-1), AMBER_BG),
        ('BOX',           (0,0), (-1,-1), 0.5, AMBER_BOR),
        ('LEFTPADDING',   (0,0), (-1,-1), 10),
        ('RIGHTPADDING',  (0,0), (-1,-1), 10),
        ('TOPPADDING',    (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    elms.append(diag_tbl)
    elms.append(Spacer(1, 4 * mm))

    # ── Medicines ────────────────────────────────────────────────────
    elms.append(_sec_label('MEDICINES PRESCRIBED', s))

    med_header = [
        Paragraph('<b>#</b>',           s['bold']),
        Paragraph('<b>Medicine Name</b>', s['bold']),
        Paragraph('<b>Dosage</b>',       s['bold']),
        Paragraph('<b>Duration</b>',     s['bold']),
        Paragraph('<b>Instructions</b>', s['bold']),
    ]
    med_rows = [med_header]

    for i, med in enumerate(prescription.medicines or []):
        row_bg = TEAL_LIGHT if i % 2 == 0 else WHITE
        med_rows.append([
            Paragraph(str(i + 1),              s['small']),
            Paragraph(f'<b>{med.get("name","")}</b>', s['bold']),
            Paragraph(med.get('dosage', ''),   s['normal']),
            Paragraph(med.get('duration', ''), s['normal']),
            Paragraph(med.get('instructions', '—'), s['small']),
        ])

    med_tbl = Table(
        med_rows,
        colWidths=[
            BODY_W * 0.07,
            BODY_W * 0.30,
            BODY_W * 0.18,
            BODY_W * 0.18,
            BODY_W * 0.27,
        ]
    )
    med_tbl.setStyle(TableStyle([
        # Header row
        ('BACKGROUND',    (0, 0), (-1, 0), TEAL_HEADER),
        ('TEXTCOLOR',     (0, 0), (-1, 0), WHITE),
        ('FONTNAME',      (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',      (0, 0), (-1, 0), 8),
        # Alternating rows
        ('ROWBACKGROUNDS',(0, 1), (-1, -1), [TEAL_LIGHT, WHITE]),
        # Grid
        ('GRID',          (0, 0), (-1, -1), 0.25, GRAY_200),
        ('BOX',           (0, 0), (-1, -1), 0.8,  TEAL_DARK),
        # Padding
        ('TOPPADDING',    (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING',   (0, 0), (-1, -1), 6),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 6),
        ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
        # Left border accent on first col
        ('LINEAFTER',     (0, 0), (0, -1), 0.5, TEAL_MID),
    ]))
    elms.append(med_tbl)
    elms.append(Spacer(1, 4 * mm))

    # ── General instructions ─────────────────────────────────────────
    if prescription.instructions:
        elms.append(_sec_label('GENERAL INSTRUCTIONS', s))
        instr_tbl = Table(
            [[Paragraph(prescription.instructions, s['normal'])]],
            colWidths=[BODY_W]
        )
        instr_tbl.setStyle(TableStyle([
            ('BACKGROUND',    (0,0), (-1,-1), GREEN_BG),
            ('BOX',           (0,0), (-1,-1), 0.5, GREEN_BOR),
            ('LEFTPADDING',   (0,0), (-1,-1), 10),
            ('RIGHTPADDING',  (0,0), (-1,-1), 10),
            ('TOPPADDING',    (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        elms.append(instr_tbl)
        elms.append(Spacer(1, 4 * mm))

    # ── Follow-up ────────────────────────────────────────────────────
    if prescription.follow_up_date:
        followup_str = prescription.follow_up_date.strftime('%d %B %Y')
        fu_tbl = Table(
            [[
                Paragraph('<b>Follow-up Date</b>', s['bold']),
                Paragraph(followup_str, s['normal']),
            ]],
            colWidths=[BODY_W * 0.35, BODY_W * 0.65]
        )
        fu_tbl.setStyle(TableStyle([
            ('BACKGROUND',    (0,0), (0,0), TEAL_DARK),
            ('TEXTCOLOR',     (0,0), (0,0), WHITE),
            ('BACKGROUND',    (1,0), (1,0), TEAL_LIGHT),
            ('BOX',           (0,0), (-1,-1), 0.5, TEAL_MID),
            ('TOPPADDING',    (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
            ('LEFTPADDING',   (0,0), (-1,-1), 10),
            ('RIGHTPADDING',  (0,0), (-1,-1), 10),
            ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ]))
        elms.append(fu_tbl)
        elms.append(Spacer(1, 5 * mm))

    # ── Signature section ────────────────────────────────────────────
    elms.append(HRFlowable(
        width='100%', thickness=0.5,
        color=GRAY_200, spaceAfter=5 * mm
    ))

    # ── Build doctor signature cell ──────────────────────────────────
    sig_doctor_rows = [
        [Paragraph("<font color=\"#6b7280\">Doctor's Signature &amp; Stamp</font>",
                   s['small'])],
    ]

    # If doctor has uploaded a signature image, embed it
    doctor_sig_path = None
    if doctor.signature:
        try:
            doctor_sig_path = doctor.signature.path
        except Exception:
            doctor_sig_path = None

    if doctor_sig_path and os.path.exists(doctor_sig_path):
        try:
            sig_img = RLImage(doctor_sig_path, width=40 * mm, height=15 * mm)
            sig_img.hAlign = 'LEFT'
            sig_doctor_rows.append([sig_img])
        except Exception:
            sig_doctor_rows.append([Spacer(1, 15 * mm)])
    else:
        sig_doctor_rows.append([Spacer(1, 15 * mm)])

    sig_doctor_rows += [
        [HRFlowable(width='75%', thickness=0.5, color=TEAL_MID)],
        [Paragraph(f'Dr. {doctor.user.full_name}', s['bold'])],
        [Paragraph(doctor.specialization, s['small'])],
        [Paragraph(f'Reg. No: {doctor.license_number}', s['small'])],
        [Paragraph(hospital_name, s['small'])],
    ]

    sig_patient = [
        [Paragraph('<font color="#6b7280">Patient Acknowledgement</font>',
                   s['small'])],
        [Spacer(1, 15 * mm)],
        [HRFlowable(width='75%', thickness=0.5, color=GRAY_500)],
        [Paragraph(patient.full_name, s['bold'])],
        [Paragraph("Patient's Signature", s['small'])],
    ]

    def _sig_inner(rows):
        t = Table(rows, colWidths=[BODY_W / 2 - 6 * mm])
        t.setStyle(TableStyle([
            ('TOPPADDING',    (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('LEFTPADDING',   (0,0), (-1,-1), 0),
            ('RIGHTPADDING',  (0,0), (-1,-1), 0),
        ]))
        return t

    sig_tbl = Table(
        [[_sig_inner(sig_patient), _sig_inner(sig_doctor_rows)]],
        colWidths=[BODY_W / 2, BODY_W / 2]
    )
    sig_tbl.setStyle(TableStyle([
        ('VALIGN',       (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING',   (0,0), (-1,-1), 4),
        ('BOTTOMPADDING',(0,0), (-1,-1), 4),
        ('LEFTPADDING',  (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('LINEAFTER',    (0,0), (0,0), 0.5, GRAY_200),
    ]))
    elms.append(sig_tbl)

    # ── Build ────────────────────────────────────────────────────────
    doc.build(elms)
    buffer.seek(0)
    return buffer