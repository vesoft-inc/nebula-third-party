#!/usr/bin/env python3
# Copyright (c) 2026 vesoft inc. All rights reserved.

import argparse
from pathlib import Path
import hashlib
import json
import os
import shutil
import tarfile
from urllib.request import urlopen
import zipfile

parser = argparse.ArgumentParser(description="Assemble the installed Windows x64 libraries.")
parser.add_argument("output_prefix", type=Path)
parser.add_argument("--work", type=Path, default=Path.cwd())
parser.add_argument("--folly-prefix", type=Path, help="Use a separately installed Windows Folly build")
args = parser.parse_args()

work = args.work.resolve()
repo = Path(__file__).resolve().parents[1]
base = work/'dist/vesoft-third-party-5.1-windows-x64-core'
target = args.output_prefix.resolve()
install = work/'next-prefix'
source = work/'next-src'
locked = json.loads((repo/'windows/sources.json').read_text())
components = {
    'arrow': 'arrow', 'boost': 'boost', 'date': 'date', 'duckdb': 'duckdb', 'faiss': 'faiss',
    'fizz': 'fizz', 'folly': 'folly', 'gperf': 'gperf', 'inja': 'inja', 'libcurl': 'libcurl', 'llvm': 'openmp',
    'openblas': 'openblas', 'proxygen': 'proxygen', 's2geometry': 's2geometry', 'sodium': 'sodium',
    'wangle': 'wangle', 'xsimd': 'xsimd',
}
if (install/'jemalloc/lib/jemalloc.lib').is_file():
    components['jemalloc'] = 'jemalloc'
shutil.copytree(base, target, dirs_exist_ok=True)
metadata = target/'share/nebula-windows-core'
notices = ('LICENSE', 'LICENCE', 'COPYING', 'NOTICE', 'COPYRIGHT', 'PATENTS')

def add_lock(name, data):
    (metadata/f'{name}.json').write_text(json.dumps(data, indent=2)+'\n')

def checksum(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while part := f.read(1024*1024):
            h.update(part)
    return h.hexdigest()

prefixes = {name: install/path for name, path in components.items()}
if args.folly_prefix:
    prefixes['folly'] = args.folly_prefix.resolve()
for name, prefix in prefixes.items():
    shutil.copytree(prefix, target, dirs_exist_ok=True)
    add_lock(name, locked[name])
    license_dir = target/'licenses'/name
    license_dir.mkdir(parents=True, exist_ok=True)
    sources = (source/name, source/name/'openmp', source/name/'compiler-rt') if name == 'llvm' else (source/name,)
    for folder in sources:
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if path.is_file() and path.name.upper().startswith(notices):
                filename = path.name if folder.name == name else f'{folder.name}-{path.name}'
                shutil.copy2(path, license_dir/filename)

upstream = work/'upstream-windows'

# Howard Hinnant date needs IANA rules and the CLDR Windows-to-IANA mapping.
tz_sources = {
    'tzdata2025b.tar.gz': (
        'https://data.iana.org/time-zones/releases/tzdata2025b.tar.gz',
        '11810413345fc7805017e27ea9fa4885fd74cd61b2911711ad038f5d28d71474',
    ),
    'windowsZones.xml': (
        'https://raw.githubusercontent.com/unicode-org/cldr/release-48/common/supplemental/windowsZones.xml',
        '9cf3db6a31fb382fee21b70be6feba1e82766b0fcd06e6261fb7936a73e537ff',
    ),
    'cldr-license.txt': (
        'https://raw.githubusercontent.com/unicode-org/cldr/release-48/LICENSE',
        'b4c0ae8ef04f7059f96ce5bbe0467f9fe6f6d81bbe13517701dfeb961fb4d0b6',
    ),
}
for name, (url, digest) in tz_sources.items():
    archive = upstream/name
    if not archive.is_file():
        with urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f'SHA256 mismatch for {name}')
        archive.write_bytes(data)
    if checksum(archive) != digest:
        raise SystemExit(f'SHA256 mismatch for {archive}')

tzdata = target/'bin/tzdata'
tzdata.mkdir(parents=True, exist_ok=True)
tz_licenses = target/'licenses/tzdata'
tz_licenses.mkdir(parents=True, exist_ok=True)
with tarfile.open(upstream/'tzdata2025b.tar.gz') as archive:
    for name in ('version', 'africa', 'antarctica', 'asia', 'australasia', 'backward',
                 'etcetera', 'europe', 'northamerica', 'southamerica', 'leapseconds'):
        (tzdata/name).write_bytes(archive.extractfile(name).read())
    (tz_licenses/'LICENSE-IANA').write_bytes(archive.extractfile('LICENSE').read())
shutil.copy2(upstream/'windowsZones.xml', tzdata)
shutil.copy2(upstream/'cldr-license.txt', tz_licenses/'LICENSE-CLDR')
add_lock('tzdata', {name: {'url': url, 'sha256': digest}
                    for name, (url, digest) in tz_sources.items()})
for name, filename, url in (
    ('sodium', 'libsodium-1.0.18-msvc.zip', 'https://github.com/jedisct1/libsodium/releases/tag/1.0.18-RELEASE'),
    ('openblas', 'OpenBLAS-0.3.27-x64.zip', 'https://github.com/OpenMathLib/OpenBLAS/releases/tag/v0.3.27'),
):
    path = upstream/filename
    add_lock(name, {'source':locked[name], 'windows_binary':{'url':url,'archive':filename,'sha256':checksum(path)}})
tools = target/'tools/winflexbison'
tools.mkdir(parents=True, exist_ok=True)
winflex = upstream/'win_flex_bison-2.5.25.zip'
with zipfile.ZipFile(winflex) as zipped:
    zipped.extractall(tools)
for name in ('bison','flex'):
    add_lock(name, {'source':locked[name], 'windows_binary':{'archive':winflex.name,'sha256':checksum(winflex),
                                                           'url':'https://github.com/lexxmark/winflexbison/releases/tag/v2.5.25'}})
shutil.copy2(work/'next-build/arrow-builtins/nebulawindowsrt.lib', target/'lib')
census = work/'grpc-src/third_party/opencensus-proto/src'
shutil.copytree(census/'opencensus', target/'share/proto/opencensus', dirs_exist_ok=True)
add_lock('opencensus-proto', locked['opencensus-proto'])

for name in ('libopenblas.a','libopenblas.dll.a','libopenblas.exp','libopenblasp-r0.3.27.a','jemalloc.pdb'):
    (target/'lib'/name).unlink(missing_ok=True)
(target/'bin/jemalloc.pdb').unlink(missing_ok=True)
if (target/'lib/jemalloc.dll').is_file():
    (target/'lib/jemalloc.dll').replace(target/'bin/jemalloc.dll')

sodium = target/'lib/cmake/Sodium'
sodium.mkdir(parents=True, exist_ok=True)
(sodium/'SodiumConfig.cmake').write_text('''if(NOT TARGET sodium)
  get_filename_component(_sodium_prefix "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
  add_library(sodium SHARED IMPORTED)
  set_target_properties(sodium PROPERTIES
    IMPORTED_IMPLIB "${_sodium_prefix}/lib/libsodium.lib"
    IMPORTED_LOCATION "${_sodium_prefix}/bin/libsodium.dll"
    INTERFACE_INCLUDE_DIRECTORIES "${_sodium_prefix}/include")
  unset(_sodium_prefix)
endif()
''')
openblas = target/'lib/cmake/openblas/OpenBLASConfig.cmake'
openblas.write_text('''get_filename_component(_openblas_prefix "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
set(OpenBLAS_VERSION "0.3.27")
set(OpenBLAS_INCLUDE_DIRS "${_openblas_prefix}/include")
set(OpenBLAS_LIBRARIES OpenBLAS::OpenBLAS)
if(NOT TARGET OpenBLAS::OpenBLAS)
  add_library(OpenBLAS::OpenBLAS SHARED IMPORTED)
  set_target_properties(OpenBLAS::OpenBLAS PROPERTIES
    IMPORTED_IMPLIB "${_openblas_prefix}/lib/libopenblas.lib"
    IMPORTED_LOCATION "${_openblas_prefix}/bin/libopenblas.dll"
    INTERFACE_INCLUDE_DIRECTORIES "${_openblas_prefix}/include")
endif()
unset(_openblas_prefix)
''')

build_paths = [base, install/'folly', *prefixes.values(), work/'grpc-shared-prefix', install/'protobuf-shared',
               work/'release-core/build/libevent', work/'release-core/src/libevent']
for file in sorted(target.rglob('*.cmake')):
    data = file.read_text(errors='surrogateescape')
    relpath = os.path.relpath(target, file.parent)
    replacement = '${CMAKE_CURRENT_LIST_DIR}/'+relpath
    for prefix in build_paths:
        data = data.replace(str(prefix), replacement)
    if file.name.startswith('boost_') and file.name.endswith('-config.cmake'):
        data = data.replace('${_BOOST_CMAKEDIR}/../../../../next-src/boost/',
                            '${_BOOST_CMAKEDIR}/../../include')
    if file.name == 'fizz-config.cmake':
        data = data.replace('find_dependency(Sodium)', 'find_dependency(Sodium CONFIG)')
    if file.name == 'folly-config.cmake':
        data = data.replace('find_dependency(fmt)', 'find_dependency(fmt)\nfind_dependency(Threads)\nfind_dependency(gflags CONFIG)')
    if file.name == 'faiss-targets.cmake':
        data = data.replace(r'\$<LINK_ONLY:OpenMP::OpenMP_CXX>', '${_IMPORT_PREFIX}/lib/libomp.lib')
    file.write_text(data, errors='surrogateescape')

for file in sorted(target.rglob('*.pc')):
    data = file.read_text(errors='surrogateescape')
    for prefix in build_paths:
        data = data.replace(str(prefix), '${pcfiledir}/'+os.path.relpath(target, file.parent))
    if file.name == 'libfolly.pc':
        data = data.replace('Libs.private: ', 'Libs.private: -lfolly_fiber_manager -lfolly_futex -lntdll ')
    if file.name == 'openblas.pc':
        data = data.replace('win64/', '${pcfiledir}/../../').replace(
            'extralib=-defaultlib:advapi32 -lgfortran -defaultlib:advapi32 -lgfortran',
            'extralib=')
    file.write_text(data, errors='surrogateescape')

version = (base/'version-info').read_text().split('Source lock:')[0]
lock_hash = checksum(repo/'windows/sources.json')
(target/'version-info').write_text(version.replace('Profile: core + gRPC', 'Profile: extended')
                                   + f'Source lock: windows/sources.json (SHA256 {lock_hash})\n')
arrow_build = work/'next-build/arrow'
for folder in [*arrow_build.glob('*-prefix/src/*_ep'), *arrow_build.glob('_deps/*-src')]:
    if not folder.is_dir():
        continue
    for path in folder.iterdir():
        if path.is_file() and path.name.upper().startswith(notices):
            out = target/'licenses/arrow-dependencies'/folder.name
            out.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out/path.name)
print(f'{len(list(metadata.glob("*.json")))} packages staged in {target}')
