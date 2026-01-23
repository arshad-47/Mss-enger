#!/bin/bash
echo "Starting Ngrok Tunnel for ChatBlast (Port 8501)..."
echo "---------------------------------------------------"
echo "NOTE: If you see an authentication error, you need to set your authtoken (one-time setup):"
echo "   1. Get your free token at: https://dashboard.ngrok.com/get-started/your-authtoken"
echo "   2. Run this command: ngrok config add-authtoken <YOUR_TOKEN>"
echo "---------------------------------------------------"
echo ""
echo "Please copy the 'Forwarding' URL (https://....ngrok-free.app) and paste it into the App Configuration."
echo ""
ngrok http 8501
