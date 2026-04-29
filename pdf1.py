# ============================================
# UPDATED app.py WITH EMAIL FUNCTIONALITY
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
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import secrets

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# ============================================
# EMAIL CONFIGURATION - EDIT THESE VALUES
# ============================================

# For Gmail (easiest for testing)
EMAIL_ADDRESS = "your_email@gmail.com"  # Your email address
EMAIL_PASSWORD = "your_app_password"     # Gmail App Password (NOT your regular password)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587


# ============================================
# END OF EMAIL CONFIGURATION
# ============================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

shop_details = {
    "name": "TAJ GENERAL STORE",
    "address": "123 Main Bazaar, City Center",
    "phone": "+92 123 4567890",
    "gst": "GST123456"
}

def get_next_order_number():
    """Get and increment order number"""
    order_file = os.path.join(BASE_DIR, "last_order_number.txt")
    
    if os.path.exists(order_file):
        with open(order_file, 'r') as f:
            last_order = int(f.read().strip())
        order_number = last_order + 1
    else:
        order_number = 1
    
    with open(order_file, 'w') as f:
        f.write(str(order_number))
    
    return order_number

def send_email_with_pdf(customer_email, customer_name, pdf_path, order_number, total_amount):
    """
    Send PDF invoice to customer email
    """
    try:
        # Create email
        msg = MIMEMultipart()
        msg['From'] = EMAIL_ADDRESS
        msg['To'] = customer_email
        msg['Subject'] = f"Invoice #{order_number} from {shop_details['name']}"
        
        # Email body (HTML)
        body = f"""
        <html>
        <body>
            <h2>Thank You for Your Purchase!</h2>
            <p>Dear {customer_name},</p>
            <p>Thank you for shopping at <b>{shop_details['name']}</b>.</p>
            
            <h3>Order Summary:</h3>
            <p><b>Order Number:</b> #{order_number}</p>
            <p><b>Total Amount:</b> ${total_amount}</p>
            <p><b>Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            
            <h3>What's Included:</h3>
            <ul>
                <li>PDF Invoice (attached)</li>
                <li>QR Code for order verification</li>
                <li>Complete order details</li>
            </ul>
            
            <p>Please find your invoice attached to this email.</p>
            <p>You can scan the QR code on the invoice to view complete order details.</p>
            
            <hr>
            <p><b>{shop_details['name']}</b><br>
            {shop_details['address']}<br>
            Phone: {shop_details['phone']}<br>
            GST: {shop_details['gst']}</p>
            
            <p><i>This is an automatically generated email. Please do not reply.</i></p>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(body, 'html'))
        
        # Attach PDF
        with open(pdf_path, 'rb') as attachment:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename=invoice_{order_number}.pdf'
            )
            msg.attach(part)
        
        # Send email
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()  # Secure connection
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        
        print(f"✅ Email sent to {customer_email}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to send email: {str(e)}")
        return False

def generate_pdf_invoice(order_data, items, subtotal, tax_amount, total_amount, qr_temp_path):
    """Generate PDF invoice"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    invoices_dir = os.path.join(BASE_DIR, "invoices")
    os.makedirs(invoices_dir, exist_ok=True)
    pdf_filename = os.path.join(invoices_dir, f"invoice_{order_data['order_number']}_{timestamp}.pdf")
    
    # PDF Styling (customize as needed)
    PAGE_SIZE = A6
    LEFT_MARGIN = 8 * mm
    RIGHT_MARGIN = 8 * mm
    TOP_MARGIN = 8 * mm
    BOTTOM_MARGIN = 8 * mm
    
    SHOP_NAME_FONT_SIZE = 14
    SHOP_NAME_COLOR = '#1a237e'
    HEADER_FONT_SIZE = 8
    ORDER_BOX_COLOR = '#1a237e'
    ORDER_FONT_SIZE = 11
    ORDER_TEXT_COLOR = '#ffffff'
    CUSTOMER_FONT_SIZE = 8
    TABLE_HEADER_BG = '#1a237e'
    TABLE_HEADER_TEXT = '#ffffff'
    TABLE_FONT_SIZE = 7
    TOTAL_BG_COLOR = '#e8eaf6'
    TOTAL_FONT_SIZE = 12
    QR_SIZE = 40 * mm
    
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=PAGE_SIZE,
        rightMargin=RIGHT_MARGIN,
        leftMargin=LEFT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN
    )
    
    styles = getSampleStyleSheet()
    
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
    
    # Customer Info with Email
    customer_text = f"""
    <b>👤 Customer:</b> {order_data['customer']['name']}<br/>
    <b>📧 Email:</b> {order_data['customer']['email']}<br/>
    <b>📅 Date:</b> {order_data['date']} | <b>🕐 Time:</b> {order_data['time']}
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
        ('FONTSIZE', (0, 0), (-1, 0), TABLE_FONT_SIZE),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), TABLE_FONT_SIZE),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(item_table)
    story.append(Spacer(1, 3*mm))
    
    # Totals
    total_style = ParagraphStyle('Total', parent=styles['Normal'], 
                                 fontSize=10, fontName='Helvetica-Bold')
    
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
    
    doc.build(story)
    
    return pdf_filename

@app.route('/')
def index():
    """Serve the web form"""
    return render_template('index.html')

@app.route('/generate_invoice', methods=['POST'])
def generate_invoice():
    """Handle form submission and generate invoice with email"""
    try:
        # Get data from web form
        customer_name = request.form['customer_name']
        customer_email = request.form['customer_email']  # Mandatory for email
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
        tax_amount = subtotal * 0.10
        total_amount = subtotal + tax_amount
        
        # Get order number
        order_number = get_next_order_number()
        
        # Create order data
        order_data = {
            "order_number": order_number,
            "shop": shop_details,
            "customer": {
                "name": customer_name,
                "email": customer_email,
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
        
        qr_temp_path = os.path.join(BASE_DIR, f"temp_qr_{order_number}.png")
        qr_img.save(qr_temp_path)
        
        # Generate PDF
        pdf_filename = generate_pdf_invoice(order_data, items, subtotal, tax_amount, total_amount, qr_temp_path)
        
        # ============================================
        # SEND EMAIL TO CUSTOMER
        # ============================================
        email_sent = send_email_with_pdf(
            customer_email, 
            customer_name, 
            pdf_filename, 
            order_number, 
            f"{total_amount:.2f}"
        )
        
        # Save QR code permanently
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        qr_dir = os.path.join(BASE_DIR, "qr_codes")
        os.makedirs(qr_dir, exist_ok=True)
        qr_filename = os.path.join(qr_dir, f"qr_order_{order_number}_{timestamp}.png")
        qr_img.save(qr_filename)
        
        # Save JSON data
        data_dir = os.path.join(BASE_DIR, "data")
        os.makedirs(data_dir, exist_ok=True)
        json_filename = os.path.join(data_dir, f"order_{order_number}_{timestamp}.json")
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(order_data, f, indent=4)
        
        # Clean up temp file
        if os.path.exists(qr_temp_path):
            os.remove(qr_temp_path)
        
        # Return relative path for download
        pdf_relative = os.path.relpath(pdf_filename, BASE_DIR)
        
        return jsonify({
            'success': True,
            'order_number': order_number,
            'pdf_filename': pdf_relative,
            'total': f"${total_amount:.2f}",
            'email_sent': email_sent,
            'customer_email': customer_email
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download/<path:filename>')
def download(filename):
    """Download the generated PDF"""
    file_path = os.path.join(BASE_DIR, filename)
    return send_file(file_path, as_attachment=True)

def open_browser():
    """Open browser automatically"""
    webbrowser.open('http://127.0.0.1:5000')

if __name__ == '__main__':
    threading.Timer(1, open_browser).start()
    print("=" * 50)
    print("🚀 INVOICE SYSTEM WITH EMAIL STARTED")
    print("=" * 50)
    print(f"📁 Project Directory: {BASE_DIR}")
    print("🌐 Web interface: http://127.0.0.1:5000")
    print("📧 Emails will be sent to customers automatically!")
    print("=" * 50)
    app.run(debug=True, port=5000)