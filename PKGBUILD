# Arch Linux / AUR recipe for the standalone app.
#   makepkg -si
pkgname=hassetx9-controlcenter
pkgver=1.4.1
pkgrel=1
pkgdesc="Keyboard backlight, effects and per-fan control for Clevo/TUXEDO laptops"
arch=('any')
url="https://github.com/Duchkoff/HasseTX9-ControlCenter"
license=('MIT')
depends=('python' 'python-gobject' 'gtk4' 'libadwaita' 'polkit' 'dkms')
makedepends=()
install=hassetx9-controlcenter.install
source=("$pkgname::git+https://github.com/Duchkoff/HasseTX9-ControlCenter.git#tag=v$pkgver")
sha256sums=('SKIP')

package() {
  cd "$srcdir/$pkgname"

  install -Dm755 hassetx9-controlcenter "$pkgdir/usr/bin/hassetx9-controlcenter"
  install -d "$pkgdir/usr/lib/hassetx9-cc"
  cp -a hassetx9_cc driver "$pkgdir/usr/lib/hassetx9-cc/"

  install -Dm644 dev.hassetx9.ControlCenter.desktop \
    "$pkgdir/usr/share/applications/dev.hassetx9.ControlCenter.desktop"
  install -Dm644 icons/hassetx9-controlcenter.svg \
    "$pkgdir/usr/share/icons/hicolor/scalable/apps/hassetx9-controlcenter.svg"
  install -Dm644 hassetx9-controlcenter.service \
    "$pkgdir/usr/lib/systemd/user/hassetx9-controlcenter.service"
  for size in 48 64 128 256 512; do
    install -Dm644 "icons/png/hassetx9-controlcenter-$size.png" \
      "$pkgdir/usr/share/icons/hicolor/${size}x${size}/apps/hassetx9-controlcenter.png"
  done
  install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
  install -Dm644 CHANGELOG.md "$pkgdir/usr/share/doc/$pkgname/CHANGELOG.md"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
