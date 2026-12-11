# The GNIRS Instrument Sequencer V1-7 (Dec 2012), frozen and prebuilt.
#
# There is no separate IS IOC: gnirscc's startup.IS loads it into the CC crate,
#
#   ld < /gemini/GEM5/gnirs/IS/IS/bin/mv167/gmSeqAppl
#   dbLoadRecords /gemini/GEM5/gnirs/IS/IS/data/nirsSeq{,Sad}Top.db
#   pvload /gemini/GEM5/gnirs/IS/IS/data/{gmSeq,startup,loadFOC*}.pv
#
# so the boot server must carry it. Its source is still in CVS and has not been
# rebuilt since 2012; packaging the deployed tree verbatim makes `rpm -q` name
# it. Porting the source is separate work.
#
# The focus tables are TUNED IN OPERATIONS (focus{LB,LR,SB,SR}-{imaging,
# spatial,spectral}.dat, edited and backed up by date through 2026). The
# package must never overwrite them, so it does not own them: it ships
# defaults under data.dist/ and %post copies one into data/ only if data/ has
# none. A fresh server gets working tables; a live one is never touched.
#
# CONFIG REPO (REL-5082). The tables, their dated backups and the ops notes
# live in github.com/gemini-rtsw/gnirsis-config. data.dist/ is taken from it,
# and the package ships its git history so that, on first install, data/
# becomes a git work tree of that repo (data/.git), as gnirscc does with
# gnirscc-config. Sci/ops edit the tables and write backups from their own
# accounts, so data/ and the tables are writable by any user.
#
# Build: tools/linux-build/rpm/build-dep-rpms.sh gnirs-is, with the
# gnirsis-config checkout mounted at /cfgrepo ($GNIRSIS_CONFIG).

%global _binaries_in_noarch_packages_terminate_build 0
%global _build_id_links none
%global __os_install_post %{nil}
%global debug_package %{nil}
%global isdir /gemini/GEM5/gnirs/IS/IS
%global gmseq_sha256 056c5dfb248c65e9597a9dbe8c97ca82f96d3967a8359b932a0172690dbc77a7
%{!?cfgrepo:%global cfgrepo /cfgrepo}
%global cfgremote git@github.com:gemini-rtsw/gnirsis-config.git
%global tuned focusLB-imaging.dat focusLB-spatial.dat focusLB-spectral.dat focusLR-imaging.dat focusLR-spatial.dat focusLR-spectral.dat focusSB-imaging.dat focusSB-spatial.dat focusSB-spectral.dat focusSR-imaging.dat focusSR-spatial.dat focusSR-spectral.dat

Name:           gnirs-is
Version:        1.7
Release:        2%{?dist}
Summary:        GNIRS Instrument Sequencer V1-7 (prebuilt, loaded by the gnirscc crate)
License:        Proprietary Gemini (org-internal)
AutoReqProv:    no
BuildArch:      noarch
Requires:       gem5-epics-runtime
BuildRequires:  git

%description
The deployed GNIRS Instrument Sequencer V1-7 tree at %{isdir}: gmSeqAppl
(a.out mc68020, built Dec 2012) and the startup scripts, databases, .pv and
LUT files the GNIRS CC crate's startup.IS loads. The operations-tuned focus
tables are shipped as defaults under data.dist/ and installed only where none
exist; on first install data/ becomes a git work tree of gnirsis-config.

%build
# Config repo: a clone of the gnirsis-config checkout, on main, tracking
# origin/main, with origin pointed back at GitHub.
for t in %{tuned}; do
    [ -f %{cfgrepo}/$t ] || { echo "ERROR: %{cfgrepo}/$t missing -- mount the gnirsis-config checkout" >&2; exit 1; }
done
pin=$(git -c safe.directory='*' -C "%{cfgrepo}" rev-parse HEAD)
rm -rf config-repo
git -c safe.directory='*' clone -q --no-local "file://%{cfgrepo}" config-repo
git -C config-repo checkout -q -B main "$pin"
git -C config-repo update-ref refs/remotes/origin/main HEAD
git -C config-repo branch -q --set-upstream-to=origin/main main
git -C config-repo remote set-url origin %{cfgremote}
# Sci/ops commit from their own accounts: new objects world-writable.
git -C config-repo config core.sharedRepository world
[ -z "$(git -C config-repo status --porcelain)" ] || { echo "ERROR: config-repo work tree is not clean" >&2; exit 1; }
tar -C config-repo -czf config-repo.tar.gz .

%install
D=%{buildroot}%{isdir}
mkdir -p $D/data $D/data.dist
cp -a %{trees}%{isdir}/bin %{trees}%{isdir}/include %{trees}%{isdir}/RELEASE.NOTES $D/
rm -rf $D/include/CVS $D/include/.cvsignore
for f in %{trees}%{isdir}/data/*; do
    n=$(basename "$f")
    case "$n" in
        *.20[0-9][0-9].*|README.*) continue ;;   # dated backups, ops notes
    esac
    cp -p "$f" $D/data/
done
# The tuned tables are never packaged in data/. Their defaults in data.dist/
# come from the config repo, not from the staged tree.
for t in %{tuned}; do
    rm -f $D/data/$t
    cp -p config-repo/$t $D/data.dist/$t
done
install -Dpm 0644 config-repo.tar.gz %{buildroot}%{_datadir}/%{name}/config-repo.tar.gz

# Every file startup.IS names.
for f in bin/mv167/gmSeqAppl data/nirsSeqTop.db data/nirsSeqSadTop.db data/gmSeq.pv \
         data/startup.pv data/loadFOCimaging.pv data/loadFOCspectral.pv data/loadFOCspatial.pv; do
    [ -f "$D/$f" ] || { echo "ERROR: missing $f -- startup.IS loads it" >&2; exit 1; }
done
echo "%{gmseq_sha256}  $D/bin/mv167/gmSeqAppl" | sha256sum -c -

%post
# Seed the tuned focus tables only where data/ has none. Never overwrite.
for t in %{tuned}; do
    [ -e %{isdir}/data/$t ] || cp -p %{isdir}/data.dist/$t %{isdir}/data/$t
done
# Sci/ops edit the tables and write their dated backups from their own
# accounts, so data/ (mode set in %files) and the tables are writable by all.
for t in %{tuned}; do
    chmod 0666 %{isdir}/data/$t
done
# data/ is root's and git refuses repos owned by someone else; allow this one.
# Only if git is installed: the package does not require it.
if command -v git >/dev/null 2>&1; then
    git config --system --get-all safe.directory 2>/dev/null | grep -qx '%{isdir}/data' || \
        git config --system --add safe.directory '%{isdir}/data' || :
fi
:

%posttrans
# First install only (no data/.git yet): make data/ a git work tree of
# gnirsis-config. Strictly additive, as in gnirscc.spec:
#  - a file already in data/ is never touched, so the live tables and the
#    package's own files stay as they are; git status shows any difference;
#  - repo files missing from data/ (e.g. dated backups) are copied in;
#  - .git is moved in last, so a half-done run leaves no .git and the next
#    install or upgrade simply tries again.
# No git needed. Any failure only prints a warning: the install still succeeds.
d=%{isdir}/data
tb=%{_datadir}/%{name}/config-repo.tar.gz
if [ -d "$d" ] && [ ! -e "$d/.git" ] && [ -r "$tb" ]; then
    t=$(mktemp -d "%{isdir}/.config-repo.XXXXXX" 2>/dev/null) || t=
    if [ -n "$t" ] && [ -d "$t" ] && tar -xzf "$tb" -C "$t" --no-same-owner; then
        (cd "$t" && find . -path ./.git -prune -o -type f -print) | while IFS= read -r f; do
            f=${f#./}
            if [ ! -e "$d/$f" ] && [ ! -L "$d/$f" ]; then
                mkdir -p "$(dirname "$d/$f")" && cp -p "$t/$f" "$d/$f" && chmod a+rw "$d/$f"
            fi
        done
        if chmod -R a+rwX "$t/.git" && mv "$t/.git" "$d/.git"; then
            echo "gnirs-is: $d is now a git work tree of gnirsis-config (git status there)" >&2
        else
            echo "gnirs-is: WARNING: could not set up $d/.git; the IS files are unaffected" >&2
        fi
    else
        echo "gnirs-is: WARNING: could not unpack $tb; the IS files are unaffected" >&2
    fi
    [ -n "$t" ] && rm -rf "$t"
fi
exit 0

%files
%defattr(-,root,root,-)
%dir %{isdir}
%{isdir}/bin
%{isdir}/include
%{isdir}/RELEASE.NOTES
%dir %attr(0777,root,root) %{isdir}/data
%{isdir}/data/*
%{isdir}/data.dist
%dir %{_datadir}/%{name}
%{_datadir}/%{name}/config-repo.tar.gz

%changelog
* Fri Dec 11 2026 Hawi Stecher <hawi.stecher@noirlab.edu> - 1.7-2
- REL-5082: sci/ops could not edit the focus tables (root 0644, data/ 0755).
  data/ is now 0777 and the 12 tables 0666, as gnirscc does for its tuned
  files. The tables move to github.com/gemini-rtsw/gnirsis-config: data.dist/
  is taken from it and, on first install, data/ becomes a git work tree of it
  (additive; live files are never touched).

* Thu Oct 08 2026 Hawi Stecher <hawi.stecher@noirlab.edu> - 1.7-1
- Initial packaging for the gnirscc Linux rehost (REL-5050) of the deployed
  pisces:/export/gemini/GEM5/gnirs/IS/IS (V1-7, built 3 Dec 2012).
  gmSeqAppl sha256
  056c5dfb248c65e9597a9dbe8c97ca82f96d3967a8359b932a0172690dbc77a7; focus tables as of 2026-10-08 under
  data.dist/. NOTE data/README.2024.05.20 on pisces records an open
  operational workaround (SR focus tables overwritten with SB copies); it is
  not shipped and is not addressed here.
