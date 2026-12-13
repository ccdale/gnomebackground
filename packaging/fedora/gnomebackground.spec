Name:           gnomebackground
Version:        1.0
Release:        1%{?dist}
Summary:        Keep a GNOME wallpaper slideshow in sync with a directory
License:        GPL-3.0-or-later
URL:            https://github.com/ccdale/gnomebackground
# Generated from the three immutable upstream commits; see the packaging README.
Source0:        gnomebackground-suite-%{version}.tar.gz
BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  python3-build
BuildRequires:  python3-hatchling
BuildRequires:  python3-installer
BuildRequires:  python3-pytest
BuildRequires:  python3-watchdog >= 6.0
BuildRequires:  python3-gobject >= 3.50
BuildRequires:  python3-cairo
BuildRequires:  gtk4 >= 4.10
BuildRequires:  desktop-file-utils
BuildRequires:  xorg-x11-server-Xvfb
BuildRequires:  xorg-x11-xauth
BuildRequires:  dbus-daemon
BuildRequires:  systemd-rpm-macros
Requires:       python3 >= 3.13
Requires:       python3-watchdog >= 6.0
Requires:       glib2
Requires:       gsettings-desktop-schemas
Requires:       systemd

%description
Watches a directory recursively and updates a GNOME wallpaper slideshow.

%package picker
Summary:        Choose pictures for a GNOME wallpaper slideshow
Requires:       python3 >= 3.13
Requires:       python3-gobject >= 3.50
Requires:       gobject-introspection
Requires:       gtk4

%description picker
Browse pictures and copy or move selected files into a slideshow directory.

%package aspect
Summary:        Crop pictures to the wallpaper aspect ratio
Requires:       python3 >= 3.13
Requires:       python3-gobject >= 3.50
Requires:       python3-cairo
Requires:       gobject-introspection
Requires:       gtk4 >= 4.10

%description aspect
Find and crop pictures that do not match the target aspect ratio.

%package suite
Summary:        Complete GNOME wallpaper slideshow suite
Requires:       gnomebackground = %{version}-%{release}
Requires:       gnomebackground-picker = %{version}-%{release}
Requires:       gnomebackground-aspect = %{version}-%{release}

%description suite
Installs the slideshow watcher and both graphical companion applications.

%prep
%autosetup -n gnomebackground-suite-%{version}

%build
for project in watcher picker aspect; do
    (cd "$project" && python3 -m build --wheel --no-isolation)
done

%install
for project in watcher picker aspect; do
    /usr/bin/python3 -m installer --destdir=%{buildroot} --prefix=%{_prefix} "$project"/dist/*.whl
done
for executable in gnomebackground gnomebackground-picker gnomebackground-aspect; do
    head -n 1 "%{buildroot}%{_bindir}/$executable" | grep -Fxq '#!/usr/bin/python3'
done
install -Dm644 watcher/configs/gnomebackground %{buildroot}%{_datadir}/gnomebackground/gnomebackground.conf
install -d %{buildroot}%{_userunitdir} %{buildroot}%{_datadir}/applications
sed -e '/^WorkingDirectory=@WORKDIR@$/d' -e 's|^ExecStart=@UV@.*$|ExecStart=/usr/bin/gnomebackground|' \
    watcher/configs/gnomebackground.service > %{buildroot}%{_userunitdir}/gnomebackground.service
grep -Fxq 'ExecStart=/usr/bin/gnomebackground' %{buildroot}%{_userunitdir}/gnomebackground.service
! grep -q '^WorkingDirectory=' %{buildroot}%{_userunitdir}/gnomebackground.service
sed 's|^Exec=@EXEC@$|Exec=/usr/bin/gnomebackground-picker|' picker/data/io.github.ccdale.GnomebackgroundPicker.desktop.in \
    > %{buildroot}%{_datadir}/applications/io.github.ccdale.GnomebackgroundPicker.desktop
sed 's|^Exec=@EXEC@$|Exec=/usr/bin/gnomebackground-aspect|' aspect/data/io.github.ccdale.GnomebackgroundAspect.desktop.in \
    > %{buildroot}%{_datadir}/applications/io.github.ccdale.GnomebackgroundAspect.desktop
grep -Fxq 'Exec=/usr/bin/gnomebackground-picker' %{buildroot}%{_datadir}/applications/io.github.ccdale.GnomebackgroundPicker.desktop
grep -Fxq 'Exec=/usr/bin/gnomebackground-aspect' %{buildroot}%{_datadir}/applications/io.github.ccdale.GnomebackgroundAspect.desktop

%check
for project in watcher picker aspect; do
    (cd "$project" && PYTHONPATH="$PWD/src" GDK_BACKEND=x11 GSK_RENDERER=cairo \
        xvfb-run -a dbus-run-session -- python3 -m pytest -q --ignore=tests/test_install.py)
done
desktop-file-validate %{buildroot}%{_datadir}/applications/*.desktop

%files
%license watcher/LICENSE
%{_bindir}/gnomebackground
%{_userunitdir}/gnomebackground.service
%{_datadir}/gnomebackground/
%{python3_sitelib}/gnomebackground/
%{python3_sitelib}/gnomebackground-*.dist-info/

%files picker
%license picker/LICENSE
%{_bindir}/gnomebackground-picker
%{_datadir}/applications/io.github.ccdale.GnomebackgroundPicker.desktop
%{python3_sitelib}/gnomebackground_picker/
%{python3_sitelib}/gnomebackground_picker-*.dist-info/

%files aspect
%license aspect/LICENSE
%{_bindir}/gnomebackground-aspect
%{_datadir}/applications/io.github.ccdale.GnomebackgroundAspect.desktop
%{python3_sitelib}/gnomebackground_aspect/
%{python3_sitelib}/gnomebackground_aspect-*.dist-info/

%files suite

%changelog
* Sun Dec 13 2026 ccdale <chris.charles.allison+git@gmail.com> - 1.0-1
- Release version 1.0.

* Sun Dec 13 2026 ccdale <chris.charles.allison+git@gmail.com> - 0.1.0-1
- Initial local packaging of the wallpaper suite.
