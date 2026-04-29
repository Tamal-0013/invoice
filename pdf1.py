# ============================================
# NEW FILE: app.py - WEB APPLICATION
# ============================================

from flask import Flask, render_template, request, jsonify, send_file
import qrcode
import os
import json
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A6
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
import webbrowser
import threading

app = Flask(__name__)

# Shop Information
shop_details = {
    "name": "TAJ GENERAL STORE",
    "address": "123 Main Bazaar, City Center",
    "phone": "+92 123 4567890",
    "gst": "GST123456"
}

# ============================================
# 🎨 CUSTOMIZATION SECTION - EDIT THESE VALUES
# ============================================

# PAGE SETTINGS
PAGE_SIZE = A6
LEFT_MARGIN = 8 * mm
RIGHT_MARGIN = 8 * mm
TOP_MARGIN = 8 * mm
BOTTOM_MARGIN = 8 * mm

# SHOP HEADER STYLES
SHOP_NAME_FONT_SIZE = 14
SHOP_NAME_COLOR = '#1a237e'
HEADER_FONT_SIZE = 8

# ORDER NUMBER STYLES
ORDER_BOX_COLOR = '#1a237e'
ORDER_FONT_SIZE = 11
ORDER_TEXT_COLOR = '#ffffff'

# CUSTOMER SECTION STYLES
CUSTOMER_FONT_SIZE = 8
DATE_FONT_SIZE = 8

# TABLE STYLES
TABLE_HEADER_BG = '#1a237e'
TABLE_HEADER_TEXT = '#ffffff'
TABLE_FONT_SIZE = 7
TABLE_HEADER_FONT_SIZE = 7

# TOTALS STYLES
TOTAL_BG_COLOR = '#e8eaf6'
SUBTOTAL_FONT_SIZE = 10
TOTAL_FONT_SIZE = 12

# QR CODE STYLES
QR_SIZE = 40 * mm
QR_LABEL_FONT_SIZE = 7

# ============================================
# END OF CUSTOMIZATION
# ============================================

def get_next_order_number():
    """Get and increment order number"""
    order_file = "last_order_number.txt"
    
    if os.path.exists(order_file):
        with open(order_file, 'r') as f:
            last_order = int(f.read().strip())
        order_number = last_order + 1
    else:
        order_number = 1
    
    with open(order_file, 'w') as f:
        f.write(str(order_number))
    
    return order_number

def generate_pdf_invoice(order_data, items, subtotal, tax_amount, total_amount, qr_temp_path):
    """Generate PDF invoice"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_filename = f"invoices/invoice_{order_data['order_number']}_{timestamp}.pdf"
    
    os.makedirs("invoices", exist_ok=True)
    
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=PAGE_SIZE,
        rightMargin=RIGHT_MARGIN,
        leftMargin=LEFT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN
    )
    
    styles = getSampleStyleSheet()
    
    # Define styles
    shop_style = ParagraphStyle('ShopStyle', parent=styles['Normal'], 
                                fontSize=SHOP_NAME_FONT_SIZE, fontName='Helvetica-Bold',
                                textColor=colors.HexColor(SHOP_NAME_COLOR), alignment=1, spaceAfter=2)
    
    header_style = ParagraphStyle('Header', parent=styles['Normal'], 
                                  fontSize=HEADER_FONT_SIZE, textColor=colors.grey, alignment=1, spaceAfter=1)
    
    order_style = ParagraphStyle('OrderNumber', parent=styles['Normal'], 
                                 fontSize=ORDER_FONT_SIZE, textColor=colors.HexColor(ORDER_TEXT_COLOR), alignment=1)
    
    customer_style = ParagraphStyle('CustomerInfo', parent=styles['Normal'], 
                                    fontSize=CUSTOMER_FONT_SIZE, textColor=colors.black, leading=10)
    
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], 
                                  fontSize=TABLE_FONT_SIZE, leading=9)
    
    total_style = ParagraphStyle('Total', parent=styles['Normal'], 
                                 fontSize=SUBTOTAL_FONT_SIZE, fontName='Helvetica-Bold')
    
    story = []
    
    # Shop Header
    story.append(Paragraph(shop_details['name'], shop_style))
    story.append(Paragraph(shop_details['address'], header_style))
    story.append(Paragraph(f"📞 {shop_details['phone']} | GST: {shop_details['gst']}", header_style))
    story.append(Spacer(1, 3*mm))
    
    # Order Number Box
    order_table = Table([[Paragraph(f"ORDER #{order_data['order_number']}", order_style)]], colWidths=[80*mm])
    order_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(ORDER_BOX_COLOR)),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(order_table)
    story.append(Spacer(1, 3*mm))
    
    # Customer Info
    customer_text = f"""
    <b>👤 Customer:</b> {order_data['customer']['name']}<br/>
    <b>📧 Email:</b> {order_data['customer']['email']}<br/>
    <b>📅 Date:</b> {order_data['date']} | <b>🕐 Time:</b> {order_data['time']}<br/>
    <b>📱 Phone:</b> {order_data['customer']['phone']}
    """
    story.append(Paragraph(customer_text, customer_style))
    story.append(Spacer(1, 3*mm))
    
    # Items Table
    table_data = [['ITEM', 'QTY', 'PRICE', 'TOTAL']]
    for item in items:
        table_data.append([
            Paragraph(item['name'][:25], normal_style),
            str(item['quantity']),
            f"${item['price']:.2f}",
            f"${item['total']:.2f}"
        ])
    
    col_widths = [38*mm, 10*mm, 15*mm, 17*mm]
    item_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    item_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(TABLE_HEADER_BG)),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor(TABLE_HEADER_TEXT)),
        ('ALIGN', (1, 1), (1, -1), 'CENTER'),
        ('ALIGN', (2, 1), (3, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), TABLE_HEADER_FONT_SIZE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), TABLE_FONT_SIZE),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(item_table)
    story.append(Spacer(1, 3*mm))
    
    # Totals
    story.append(Paragraph(f"<b>Subtotal:</b> ${subtotal:.2f}", total_style))
    story.append(Paragraph(f"<b>Tax (10%):</b> ${tax_amount:.2f}", total_style))
    story.append(Spacer(1, 2*mm))
    
    # Total with background
    total_data = [[Paragraph(f"<b>TOTAL:</b>", total_style), 
                   Paragraph(f"<b>${total_amount:.2f}</b>", total_style)]]
    total_table = Table(total_data, colWidths=[40*mm, 40*mm])
    total_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(TOTAL_BG_COLOR)),
        ('FONTSIZE', (0, 0), (-1, -1), TOTAL_FONT_SIZE),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
    ]))
    story.append(total_table)
    story.append(Spacer(1, 4*mm))
    
    # QR Code
    story.append(Paragraph("<b>📱 SCAN FOR COMPLETE ORDER</b>", normal_style))
    story.append(Spacer(1, 2*mm))
    
    qr_for_pdf = Image(qr_temp_path, width=QR_SIZE, height=QR_SIZE)
    qr_for_pdf.hAlign = 'CENTER'
    story.append(qr_for_pdf)
    story.append(Spacer(1, 2*mm))
    
    qr_label = f"""<font size="{QR_LABEL_FONT_SIZE}">QR contains: Shop Info • Order #{order_data['order_number']}<br/>Customer Details • All Items • Total Amount</font>"""
    story.append(Paragraph(qr_label, header_style))
    
    doc.build(story)
    
    return pdf_filename

@app.route('/')
def index():
    """Serve the web form"""
    return render_template('index.html')

@app.route('/generate_invoice', methods=['POST'])
def generate_invoice():
    """Handle form submission and generate invoice"""
    try:
        # Get data from web form
        customer_name = request.form['customer_name']
        customer_email = request.form['customer_email']  # NEW: Mandatory email
        customer_phone = request.form.get('customer_phone', 'N/A')
        
        # Get items from form
        items = []
        item_names = request.form.getlist('item_name[]')
        item_prices = request.form.getlist('item_price[]')
        item_qtys = request.form.getlist('item_qty[]')
        
        for i in range(len(item_names)):
            if item_names[i] and item_prices[i]:
                qty = int(item_qtys[i]) if item_qtys[i] else 1
                price = float(item_prices[i])
                items.append({
                    "name": item_names[i],
                    "price": price,
                    "quantity": qty,
                    "total": price * qty
                })
        
        

        # Calculate totals
        subtotal = sum(item['total'] for item in items)
        tax_amount = subtotal * 0.15
        total_amount = subtotal + tax_amount
        
        # Get order number
        order_number = get_next_order_number()
        
        # Create order data
        order_data = {
            "order_number": order_number,
            "shop": shop_details,
            "customer": {
                "name": customer_name,
                "email": customer_email,  # NEW: Email added
                "phone": customer_phone
            },
            "date": datetime.now().strftime("%Y-%m-%d"),
            "time": datetime.now().strftime("%I:%M:%S %p"),
            "items": items,
            "subtotal": round(subtotal, 2),
            "tax_percent": 10,
            "tax_amount": round(tax_amount, 2),
            "total": round(total_amount, 2)
        }
        
        # Generate QR code
        qr_json_data = json.dumps(order_data, indent=2)
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, 
                          box_size=10, border=4)
        qr.add_data(qr_json_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        qr_temp_path = f"temp_qr_{order_number}.png"
        qr_img.save(qr_temp_path)
        
        # Generate PDF
        pdf_filename = generate_pdf_invoice(order_data, items, subtotal, tax_amount, total_amount, qr_temp_path)
        
        # Save QR code permanently
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        qr_filename = f"qr_codes/qr_order_{order_number}_{timestamp}.png"
        os.makedirs("qr_codes", exist_ok=True)
        qr_img.save(qr_filename)
        
        # Save JSON data
        json_filename = f"data/order_{order_number}_{timestamp}.json"
        os.makedirs("data", exist_ok=True)
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(order_data, f, indent=4)
        
        # Clean up temp file
        if os.path.exists(qr_temp_path):
            os.remove(qr_temp_path)
        
        return jsonify({
            'success': True,
            'order_number': order_number,
            'pdf_filename': pdf_filename,
            'total': f"${total_amount:.2f}"
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download/<filename>')
def download(filename):
    """Download the generated PDF"""
    return send_file(filename, as_attachment=True)

def open_browser():
    """Open browser automatically"""
    webbrowser.open('http://127.0.0.1:5000')

if __name__ == '__main__':
    # Open browser after 1 second
    threading.Timer(1, open_browser).start()
    print("=" * 50)
    print("🚀 INVOICE SYSTEM STARTED")
    print("=" * 50)
    print("🌐 Web interface: http://127.0.0.1:5000")
    print("📝 Fill the form and generate PDF invoices")
    print("=" * 50)
    app.run(debug=True, port=5000)