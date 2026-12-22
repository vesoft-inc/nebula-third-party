// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <arrow/adapters/orc/adapter.h>
#include <arrow/api.h>
#include <arrow/dataset/api.h>
#include <arrow/compute/api.h>
#include <arrow/filesystem/gcsfs.h>
#include <arrow/filesystem/localfs.h>
#include <arrow/filesystem/s3fs.h>
#include <arrow/io/api.h>
#include <parquet/arrow/writer.h>

#include <cmath>
#include <iostream>

arrow::Status ProbeArrow(const std::string& parquet_path, const std::string& endpoint) {
    auto* pool = arrow::default_memory_pool();
    arrow::Int64Builder builder;
    const std::vector<int64_t> values = {11, 22, 33};
    ARROW_RETURN_NOT_OK(builder.AppendValues(values));
    ARROW_ASSIGN_OR_RAISE(auto array, builder.Finish());
    ARROW_ASSIGN_OR_RAISE(auto variance,
                          arrow::compute::CallFunction("variance", {array}));
    const auto& value = static_cast<const arrow::DoubleScalar&>(*variance.scalar());
    if (!value.is_valid || std::abs(value.value - 242.0 / 3.0) > 1e-9) {
        return arrow::Status::Invalid("Arrow integer variance differs");
    }
    auto table = arrow::Table::Make(arrow::schema({arrow::field("value", arrow::int64())}),
                                    {array});

    ARROW_ASSIGN_OR_RAISE(auto pq, arrow::io::FileOutputStream::Open(parquet_path));
    ARROW_RETURN_NOT_OK(parquet::arrow::WriteTable(*table, pool, pq, 2));
    ARROW_RETURN_NOT_OK(pq->Close());
    ARROW_ASSIGN_OR_RAISE(auto factory, arrow::dataset::FileSystemDatasetFactory::Make(
        std::make_shared<arrow::fs::LocalFileSystem>(), std::vector<std::string>{parquet_path},
        std::make_shared<arrow::dataset::ParquetFileFormat>(), {}));
    ARROW_ASSIGN_OR_RAISE(auto dataset, factory->Finish());
    ARROW_ASSIGN_OR_RAISE(auto scan_builder, dataset->NewScan());
    ARROW_ASSIGN_OR_RAISE(auto scanner, scan_builder->Finish());
    ARROW_ASSIGN_OR_RAISE(auto parquet_table, scanner->ToTable());
    if (!table->Equals(*parquet_table, false)) {
        return arrow::Status::Invalid("Parquet dataset round-trip differs");
    }

    ARROW_ASSIGN_OR_RAISE(auto orc_out, arrow::io::BufferOutputStream::Create());
    ARROW_ASSIGN_OR_RAISE(auto orc_writer,
                          arrow::adapters::orc::ORCFileWriter::Open(orc_out.get()));
    ARROW_RETURN_NOT_OK(orc_writer->Write(*table));
    ARROW_RETURN_NOT_OK(orc_writer->Close());
    ARROW_ASSIGN_OR_RAISE(auto orc_bytes, orc_out->Finish());
    ARROW_ASSIGN_OR_RAISE(auto orc_reader, arrow::adapters::orc::ORCFileReader::Open(
        std::make_shared<arrow::io::BufferReader>(orc_bytes), pool));
    ARROW_ASSIGN_OR_RAISE(auto orc_table, orc_reader->Read());
    if (!table->Equals(*orc_table, false)) {
        return arrow::Status::Invalid("ORC round-trip differs");
    }

    auto s3_options = arrow::fs::S3Options::Anonymous();
    s3_options.scheme = "http";
    s3_options.endpoint_override = endpoint;
    s3_options.region = "us-east-1";
    ARROW_ASSIGN_OR_RAISE(auto s3, arrow::fs::S3FileSystem::Make(s3_options));
    ARROW_ASSIGN_OR_RAISE(auto s3_info, s3->GetFileInfo("sdk-bucket/probe"));
    if (!s3_info.IsFile() || s3_info.size() != 5) {
        return arrow::Status::Invalid("S3 metadata differs");
    }

    auto gcs_options = arrow::fs::GcsOptions::Anonymous();
    gcs_options.scheme = "http";
    gcs_options.endpoint_override = endpoint;
    auto gcs = arrow::fs::GcsFileSystem::Make(gcs_options);
    ARROW_ASSIGN_OR_RAISE(auto gcs_info, gcs->GetFileInfo("sdk-bucket/probe"));
    if (!gcs_info.IsFile() || gcs_info.size() != 5) {
        return arrow::Status::Invalid("GCS metadata differs");
    }

    return arrow::Status::OK();
}

int main(int argc, char** argv) {
    if (argc != 3) {
        return 1;
    }
    auto status = arrow::fs::InitializeS3(arrow::fs::S3GlobalOptions::Defaults());
    if (!status.ok()) {
        std::cerr << status.ToString() << '\n';
        return 1;
    }
    status = ProbeArrow(argv[1], argv[2]);
    auto finalized = arrow::fs::FinalizeS3();
    if (!status.ok() || !finalized.ok()) {
        std::cerr << status.ToString() << '\n' << finalized.ToString() << '\n';
        return 1;
    }
    return 0;
}
