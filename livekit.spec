# Recreate the vendor archive after a version bump:
#   tar xf livekit-VERSION.tar.gz && cd livekit-VERSION
#   GOTOOLCHAIN=local go mod vendor
#   tar -C . -cf - vendor | zstd -T0 -10 -o ../livekit-VERSION-vendor.tar.zst
#   abb store livekit-VERSION.tar.gz livekit-VERSION-vendor.tar.zst
#
# CGO_ENABLED=0. On Linux this tree has no cgo: the qdisc counters use
# netlink from Go. The binary is static because that is how the Go
# toolchain links when cgo is off. Nothing here is a bundled C library.

%undefine _debugsource_packages
%global debug_package %{nil}

Name:		livekit
Version:	1.13.11
Release:	1
Summary:	WebRTC media server
License:	Apache-2.0
Group:		System/Servers
URL:		https://github.com/livekit/livekit
Source0:	https://github.com/livekit/livekit/archive/refs/tags/v%{version}.tar.gz#/livekit-%{version}.tar.gz
Source1:	livekit-%{version}-vendor.tar.zst
Source2:	livekit.sysconfig
Source3:	livekit.service
Source4:	livekit-setup
Source5:	README.omv

BuildRequires:	golang >= 1.26
BuildRequires:	zstd
Requires:	openssl
Requires(post):	systemd
Requires(posttrans):	systemd

%description
LiveKit is a WebRTC selective forwarding unit. This package serves
MatrixRTC calls for Element together with lk-jwt-service, which is the
piece that knows about Matrix. The service listens on 127.0.0.1 unless
/etc/sysconfig/livekit says otherwise.

%prep
# autosetup forwards only one -a. The module tarball is that one;
# the vendor tree is a second archive.
%autosetup -n livekit-%{version} -p1
/usr/bin/rpmuncompress -x %{SOURCE1}

%build
export GOTOOLCHAIN=local
export GO111MODULE=on
export GOFLAGS=-mod=vendor
export CGO_ENABLED=0
cd cmd/server
go build -buildvcs=false -trimpath -ldflags "-s -w" -o livekit-server .

%install
install -D -m 0755 cmd/server/livekit-server %{buildroot}%{_bindir}/livekit-server
install -D -m 0755 %{SOURCE4} %{buildroot}%{_libexecdir}/livekit-setup
install -D -m 0644 %{SOURCE3} %{buildroot}%{_unitdir}/livekit.service
install -D -m 0644 %{SOURCE2} %{buildroot}%{_sysconfdir}/sysconfig/livekit
install -d -m 0755 %{buildroot}%{_sysconfdir}/livekit
touch %{buildroot}%{_sysconfdir}/livekit/livekit.yaml
touch %{buildroot}%{_sysconfdir}/livekit/key
mkdir -p %{buildroot}%{_sysusersdir}
cat >%{buildroot}%{_sysusersdir}/livekit.conf <<'EOF'
u	livekit	-	"LiveKit SFU"	/var/lib/livekit	%{_bindir}/nologin
EOF
cp -p %{SOURCE5} README.omv

%post
# The sysusers file trigger runs after %%posttrans. Create the account
# first so enable --now can start the service as this user.
systemd-sysusers %{_sysusersdir}/livekit.conf >/dev/null 2>&1 || :

%posttrans
systemctl daemon-reload >/dev/null 2>&1 || :
systemctl enable --now livekit.service >/dev/null 2>&1 || :
if [ "${1:-1}" -gt 1 ]; then
	systemctl try-restart livekit.service >/dev/null 2>&1 || :
fi

%postun
if [ "$1" = 0 ]; then
	systemctl disable --now livekit.service >/dev/null 2>&1 || :
fi

%files
%license LICENSE
%doc README.md README.omv
%{_bindir}/livekit-server
%{_libexecdir}/livekit-setup
%{_unitdir}/livekit.service
%{_sysusersdir}/livekit.conf
%config(noreplace) %{_sysconfdir}/sysconfig/livekit
%dir %{_sysconfdir}/livekit
%ghost %config(noreplace) %{_sysconfdir}/livekit/livekit.yaml
%ghost %config(noreplace) %{_sysconfdir}/livekit/key
