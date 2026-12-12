cmake_minimum_required(VERSION 3.21)
project(QuirewiseDist VERSION 0.9.0 LANGUAGES C)

# Quirewise distribution superbuild (native flavor).
#
# Builds the v0.5 native packages from the source workspace, the `quirewise`
# CLI, the C API shim used by the Python/Zig packages, and a C example.
# The source workspace is never modified by this build.

set(QUIREWISE_WORKSPACE "" CACHE PATH "Quirewise source workspace")
if(NOT QUIREWISE_WORKSPACE)
    get_filename_component(QUIREWISE_WORKSPACE
        "${CMAKE_CURRENT_SOURCE_DIR}/../../Quirewise" ABSOLUTE)
endif()
get_filename_component(QUIREWISE_WORKSPACE "${QUIREWISE_WORKSPACE}" ABSOLUTE)
if(NOT EXISTS "${QUIREWISE_WORKSPACE}/libraries/quirewise-core/CMakeLists.txt")
    message(FATAL_ERROR
        "QUIREWISE_WORKSPACE does not point at a Quirewise checkout: "
        "${QUIREWISE_WORKSPACE}")
endif()
message(STATUS "Quirewise workspace: ${QUIREWISE_WORKSPACE}")
get_filename_component(QUIREWISE_DIST_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)

option(QUIREWISE_BUILD_SHARED "Build the component libraries as shared libraries" OFF)
set(QUIREWISE_BUILD_SHARED "${QUIREWISE_BUILD_SHARED}" CACHE BOOL "" FORCE)
set(QUIREWISE_FLAVOR "native" CACHE STRING "native or full")
set_property(CACHE QUIREWISE_FLAVOR PROPERTY STRINGS native full)
set(QUIREWISE_PRODUCT_VERSION "${PROJECT_VERSION}" CACHE STRING "")
include(CTest)

# Adds one native package from the workspace. The provider packages expect
# QUIREWISE_<NAME>_SOURCE_DIR, so the cache variable is set before configure.
function(qw_add_package NAME DIRECTORY)
    set(_variable "QUIREWISE_${NAME}_SOURCE_DIR")
    set(${_variable} "${QUIREWISE_WORKSPACE}/libraries/${DIRECTORY}"
        CACHE PATH "" FORCE)
    add_subdirectory("${${_variable}}" "${CMAKE_BINARY_DIR}/${DIRECTORY}")
endfunction()

# Shared type vocabulary: every package depends on it.
qw_add_package(TYPES quirewise-types)
# Standalone codec packages extracted from the monolithic libraries.
# DEFLATE is consumed by BASE and PNG, so it comes first.
qw_add_package(DEFLATE quirewise-deflate)
qw_add_package(LZMA quirewise-lzma)
qw_add_package(CORE quirewise-core)
qw_add_package(CRYPTO quirewise-crypto)
qw_add_package(CHARSET quirewise-charset)
qw_add_package(JBIG2 quirewise-jbig2)
qw_add_package(CCITT quirewise-ccitt)
qw_add_package(JPEG quirewise-jpeg)
qw_add_package(BZIP2 quirewise-bzip2)
qw_add_package(JP2 quirewise-jp2)
qw_add_package(PNG quirewise-png)
qw_add_package(TXT quirewise-txt)
qw_add_package(PDF quirewise-pdf)
# view + render + raster are one repository and one version axis now;
# the umbrella CMakeLists wires the three components internally.
qw_add_package(PDFSDK quirewise-pdf-sdk)
qw_add_package(DATA quirewise-data)
qw_add_package(ARCHIVE quirewise-archive)
if(QUIREWISE_FLAVOR STREQUAL "full")
    qw_add_package(IMAGE quirewise-image)
    set(QUIREWISE_OFFICE_ABSORBED ON CACHE BOOL "" FORCE)
else()
    set(QUIREWISE_OFFICE_ABSORBED OFF CACHE BOOL "" FORCE)
endif()
qw_add_package(OFFICE quirewise-office)
qw_add_package(EBOOK quirewise-ebook)

if(QUIREWISE_FLAVOR STREQUAL "full")
    qw_add_package(PAGE quirewise-page)
    if(EXISTS "${QUIREWISE_WORKSPACE}/libraries/quirewise-pdg/CMakeLists.txt")
        qw_add_package(PDG quirewise-pdg)
    else()
        message(STATUS "quirewise-pdg is not available; full flavor builds without PDG/PDZ")
    endif()
    qw_add_package(VECTOR quirewise-vector)
    qw_add_package(MEDIA quirewise-media)
    qw_add_package(XPS quirewise-xps)
endif()

if(NOT QUIREWISE_FLAVOR STREQUAL "full")
    foreach(_qw_extra IN ITEMS IMAGE SUBTITLE DATA TEXT COMIC ARCHIVE PAGE PDG VECTOR
                               AUDIO SPREADSHEET EBOOK_EXTRAS OFFICE_EXTRAS XPS)
        set(QUIREWISE_WITH_${_qw_extra} OFF CACHE BOOL "" FORCE)
    endforeach()
endif()

qw_add_package(CLI quirewise-cli)

# --------------------------------------------------------------- C API -----

set(QW_CAPI_LIBS
    Quirewise::Core Quirewise::Types Quirewise::Crypto Quirewise::Charset Quirewise::Txt Quirewise::Pdf Quirewise::PdfView Quirewise::PdfRaster Quirewise::Office Quirewise::Ebook)
set(QW_CAPI_DEFINITIONS QWC_BUILD_DLL=1)
if(QUIREWISE_FLAVOR STREQUAL "full")
    list(APPEND QW_CAPI_LIBS
        Quirewise::Image Quirewise::Media Quirewise::Data
        Quirewise::Archive Quirewise::Page Quirewise::Vector
        Quirewise::Xps)
    if(TARGET Quirewise::Pdg)
        list(APPEND QW_CAPI_LIBS Quirewise::Pdg)
    else()
        list(APPEND QW_CAPI_DEFINITIONS QWC_NO_PDG=1)
    endif()
    list(APPEND QW_CAPI_DEFINITIONS QWC_FULL=1)
endif()

add_library(quirewise_capi SHARED "${CMAKE_CURRENT_SOURCE_DIR}/bundle/quirewise_capi.c")
target_include_directories(quirewise_capi PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/bundle")
target_compile_definitions(quirewise_capi PRIVATE
    ${QW_CAPI_DEFINITIONS}
    QUIREWISE_PRODUCT_VERSION="${QUIREWISE_PRODUCT_VERSION}")
target_link_libraries(quirewise_capi PRIVATE ${QW_CAPI_LIBS})
if(UNIX)
    target_link_libraries(quirewise_capi PRIVATE m)
endif()
set_target_properties(quirewise_capi PROPERTIES
    OUTPUT_NAME "quirewise_capi"
    C_VISIBILITY_PRESET hidden)

add_library(quirewise_capi_static STATIC "${CMAKE_CURRENT_SOURCE_DIR}/bundle/quirewise_capi.c")
target_include_directories(quirewise_capi_static PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/bundle")
target_compile_definitions(quirewise_capi_static PRIVATE
    QWC_STATIC=1
    QUIREWISE_PRODUCT_VERSION="${QUIREWISE_PRODUCT_VERSION}")
target_compile_definitions(quirewise_capi_static PRIVATE ${QW_CAPI_DEFINITIONS})
target_link_libraries(quirewise_capi_static PRIVATE ${QW_CAPI_LIBS})
if(UNIX)
    target_link_libraries(quirewise_capi_static PRIVATE m)
endif()


if(BUILD_TESTING AND TARGET quirewise_capi_static)
    add_executable(quirewise_c_api_pdf_test "${CMAKE_CURRENT_SOURCE_DIR}/tests/capi_pdf_test.c")
    target_include_directories(quirewise_c_api_pdf_test PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/bundle")
    target_compile_definitions(quirewise_c_api_pdf_test PRIVATE QWC_STATIC=1)
    target_link_libraries(quirewise_c_api_pdf_test PRIVATE quirewise_capi_static Quirewise::Types)
    add_test(NAME quirewise_c_api_pdf_test
        COMMAND quirewise_c_api_pdf_test
                "${QUIREWISE_WORKSPACE}/libraries/quirewise-pdf-sdk/view/tests/data/pdf/cropbox.pdf"
                "${QUIREWISE_WORKSPACE}/libraries/quirewise-pdf-sdk/view/tests/data/pdf/encrypted-rc4.pdf")
endif()

add_executable(quirewise_c_api_example "${QUIREWISE_DIST_ROOT}/packaging/c/example.c")
target_include_directories(quirewise_c_api_example PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/bundle")
target_compile_definitions(quirewise_c_api_example PRIVATE QWC_STATIC=1)
target_link_libraries(quirewise_c_api_example PRIVATE quirewise_capi_static
    Quirewise::Types)

install(TARGETS quirewise_capi
    RUNTIME DESTINATION bin
    LIBRARY DESTINATION lib
    ARCHIVE DESTINATION lib)
install(TARGETS quirewise_capi_static ARCHIVE DESTINATION lib)
install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/bundle/quirewise_capi.h"
    DESTINATION include)

if(BUILD_TESTING)
    add_test(NAME quirewise_c_api_example
        COMMAND quirewise_c_api_example
                "${QUIREWISE_DIST_ROOT}/packaging/c/sample.txt")
endif()
















