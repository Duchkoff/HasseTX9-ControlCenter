# Arch Linux / AUR recipe for the standalone app.
#   makepkg -si
pkgname=hassetx9-controlcenter
pkgver=1.0.0
pkgrel=1
pkgdesc="Keyboard backlight, effects and per-fan control for Clevo/TUXEDO laptops"
arch=('any')
url="https://github.com/Duchkoff/HasseTX9-ControlCenter"
license=('MIT')
depends=('python' 'python-gobject' 'gtk4' 'libadwaita' 'polkit')
makedepends=()
source=("$pkgname::git+https://github.com/Duchkoff/HasseTX9-ControlCenter.git#tag=v$pkgver")
sha256sums=('SKIP')

package() {
  cd "$srcdir/$pkgname"

  install -Dm755 hassetx9-controlcenter "$pkgdir/usr/bin/hassetx9-controlcenter"
  install -d "$pkgdir/usr/lib/hassetx9-cc"
  cp -a hassetx9_cc "$pkgdir/usr/lib/hassetx9-cc/"

  install -Dm644 dev.hassetx9.ControlCenter.desktop \
    "$pkgdir/usr/share/applications/dev.hassetx9.ControlCenter.desktop"
  install -Dm644 icons/hassetx9-controlcenter.svg \
    "$pkgdir/usr/share/icons/hicolor/scalable/apps/hassetx9-controlcenter.svg"
  install -Dm644 hassetx9-controlcenter.service \
    "$pkgdir/usr/lib/systemd/user/hassetx9-controlcenter.service"
  install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
}
