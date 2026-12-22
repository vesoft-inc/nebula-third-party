foreach(_nebula_sdk_prefix IN ITEMS "$ENV{NEBULA_WINDOWS_WORK}/dist/vesoft-third-party-5.1-windows-x64-core" "$ENV{NEBULA_WINDOWS_WORK}/next-prefix/libcurl"
                       "$ENV{NEBULA_WINDOWS_WORK}/next-build/arrow/awssdk_ep-install"
                       "$ENV{NEBULA_WINDOWS_WORK}/next-build/arrow/crc32c_ep-install")
    list(APPEND CMAKE_PREFIX_PATH "${_nebula_sdk_prefix}")
    list(APPEND CMAKE_FIND_ROOT_PATH "${_nebula_sdk_prefix}")
endforeach()
