#!/usr/bin/env bash
# Wraps dist/Sunday_Control into dist/Sunday_Control_Linux.tar.gz with a small installer for the menu entry.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist/pkg && mkdir -p dist/pkg/Sunday_Control_Linux
cp -r dist/Sunday_Control dist/pkg/Sunday_Control_Linux/Sunday_Control
cp src/sunday_control.png dist/pkg/Sunday_Control_Linux/sunday_control.png
cat > dist/pkg/Sunday_Control_Linux/install.sh <<'EOS'
#!/usr/bin/env bash
# Adds Sunday Control to your applications menu (for this user only). Run once:  ./install.sh
set -e
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/share/applications" "$HOME/.local/share/icons"
cp "$here/sunday_control.png" "$HOME/.local/share/icons/sunday-control.png"
cat > "$HOME/.local/share/applications/sunday-control.desktop" <<EOD
[Desktop Entry]
Type=Application
Name=Sunday Control
Comment=Church service operator console
Exec=$here/Sunday_Control/Sunday_Control
Icon=$HOME/.local/share/icons/sunday-control.png
Terminal=false
Categories=AudioVideo;Presentation;
EOD
echo "Done. Look for Sunday Control in your applications menu."
EOS
chmod +x dist/pkg/Sunday_Control_Linux/install.sh dist/pkg/Sunday_Control_Linux/Sunday_Control/Sunday_Control
tar -C dist/pkg -czf dist/Sunday_Control_Linux.tar.gz Sunday_Control_Linux
rm -rf dist/pkg
echo "Made dist/Sunday_Control_Linux.tar.gz"
