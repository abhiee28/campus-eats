CAMPUS EATS NEW - CULTURE REBEL

1) Extract ZIP, open the CAMPUS_EATS_NEW folder in VS Code.
2) Open Terminal in that folder.
3) Install dependencies:
   python -m pip install -r requirements.txt
4) Run:
   python app.py
5) Open on the computer: http://127.0.0.1:5000

ADMIN LOGIN:
Username: admin
Password: CampusEats!2026
Set ADMIN_PASSWORD environment variable before running to change the initial password.

QR TABLES:
Admin page prints QR codes for 20 tables. For phones to access, run app on your PC and use its LAN IP address (e.g. http://192.168.1.10:5000) instead of localhost. You may need to allow Python through Windows Firewall for private networks. QR URL uses the host address used to open admin page.

PAYMENT:
This prototype records QRIS, transfer, or cash payment selection; it does not initiate or verify payment automatically. Admin must verify receipt before marking Paid. Use the merchant's actual QRIS/rekening details outside the app until a legitimate payment gateway is integrated.

NOTIFICATIONS:
Admin page checks new orders every 5 seconds. Browser notifications are permission-based; keep the admin dashboard open and grant notification permission. This is dashboard/browser notification polling, not push notification when browser is closed.

This prototype is for local testing. Before public deployment, add secure admin credentials, CSRF protection, upload handling, HTTPS, privacy policy, and payment gateway integration.
