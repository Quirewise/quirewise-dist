cmake_minimum_required(VERSION 3.21)
project(QuirewiseConsumer LANGUAGES C)

find_package(QuirewiseCore CONFIG REQUIRED)
find_package(QuirewiseTxt CONFIG REQUIRED)
find_package(QuirewisePdf CONFIG REQUIRED)
find_package(QuirewisePdfView CONFIG REQUIRED)
find_package(QuirewiseOffice CONFIG REQUIRED)
find_package(QuirewiseEbook CONFIG REQUIRED)

add_executable(quirewise-consumer main.c)
target_link_libraries(quirewise-consumer PRIVATE
    Quirewise::Core Quirewise::Txt Quirewise::Pdf Quirewise::PdfView
    Quirewise::Office Quirewise::Ebook)
target_compile_features(quirewise-consumer PRIVATE c_std_11)
