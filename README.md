# SD Invoice V5.2 Professional Login Layout SaaS Update Release

Added:
- Professional compact login page
- No client/superadmin dropdown on client login
- Superadmin login moved to /admin
- Client email first, then branch dropdown loads automatically
- Professional update panel on login page
- Superadmin Plan Dashboard
- Updates tab for software announcements with image URL
- Mobile responsive login layout with SD icon
- Header remains SMART DADA SOLUTION with V5.2

Login:
Client: demo@sdinvoice.com / admin / 1234
Superadmin URL: /admin
Superadmin: superadmin@sdinvoice.com / superadmin / admin123

Required Environment Variables:
SECRET_KEY=sdinvoice123
DATABASE_URL=External PostgreSQL Database URL

Build Command:
pip install -r requirements.txt

Start Command:
gunicorn app:app
