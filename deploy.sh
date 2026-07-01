#!/bin/bash
# deploy.sh - Deployment script for Ubuntu 24.04

set -e

echo "========================================="
echo "  Hadi Engine - Deployment Script"
echo "========================================="

# Update system
echo "📦 Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install Python and pip
echo "🐍 Installing Python and pip..."
sudo apt install -y python3 python3-pip python3-venv

# Install LibreOffice for document conversion
echo "📄 Installing LibreOffice..."
sudo apt install -y libreoffice libreoffice-writer libreoffice-calc libreoffice-impress

# Install Poppler for PDF processing
echo "📎 Installing Poppler..."
sudo apt install -y poppler-utils

# Install Java (required for tabula-py)
echo "☕ Installing Java..."
sudo apt install -y default-jre

# Create project directory
echo "📁 Creating project directory..."
sudo mkdir -p /var/www/hadi-engine
sudo chown -R $USER:$USER /var/www/hadi-engine
cd /var/www/hadi-engine

# Create Python virtual environment
echo "🔧 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python packages..."
pip install --upgrade pip
pip install -r requirements.txt

# Create uploads directory
mkdir -p uploads
chmod 755 uploads

# Create service file
echo "⚙️ Creating systemd service..."
sudo tee /etc/systemd/system/hadi-engine.service <<EOF
[Unit]
Description=Hadi Engine API Service
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=/var/www/hadi-engine
Environment="PATH=/var/www/hadi-engine/venv/bin"
ExecStart=/var/www/hadi-engine/venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
echo "🚀 Starting service..."
sudo systemctl daemon-reload
sudo systemctl enable hadi-engine
sudo systemctl start hadi-engine

# Install Nginx
echo "🌐 Installing Nginx..."
sudo apt install -y nginx

# Configure Nginx
echo "⚙️ Configuring Nginx..."
sudo tee /etc/nginx/sites-available/hadi-engine <<EOF
server {
    listen 80;
    server_name _;  # Change to your domain: your-domain.com

    location / {
        root /var/www/hadi-engine;
        try_files \$uri \$uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host \$host;
        proxy_cache_bypass \$http_upgrade;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Increase upload size
    client_max_body_size 500M;
}
EOF

# Enable site
sudo ln -sf /etc/nginx/sites-available/hadi-engine /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Copy HTML file to root
sudo cp index.html /var/www/hadi-engine/index.html
sudo chown www-data:www-data /var/www/hadi-engine/index.html

# Test and reload Nginx
sudo nginx -t
sudo systemctl reload nginx

# Configure firewall
echo "🔥 Configuring firewall..."
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 8000/tcp

echo "========================================="
echo "✅ Deployment complete!"
echo "========================================="
echo "Your application is running at:"
echo "  http://$(curl -s ifconfig.me)"
echo ""
echo "Check service status:"
echo "  sudo systemctl status hadi-engine"
echo ""
echo "View logs:"
echo "  sudo journalctl -u hadi-engine -f"
echo "========================================="
