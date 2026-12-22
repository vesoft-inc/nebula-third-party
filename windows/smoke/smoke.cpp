// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <winsock2.h>

#include <event2/event.h>
#include <fmt/format.h>
#include <google/protobuf/descriptor.pb.h>
#include <rocksdb/db.h>

#ifdef NEBULA_SMOKE_GRPC
#include <grpcpp/create_channel.h>
#include <grpcpp/security/credentials.h>
#endif

#include <filesystem>
#include <memory>
#include <string>

int main(int argc, char** argv) {
    if (argc != 2) {
        fmt::print(stderr, "Usage: sdk-smoke.exe <new-db-directory>\n");
        return 1;
    }
    const std::filesystem::path path(argv[1]);
    if (!std::filesystem::create_directory(path)) {
        fmt::print(stderr, "Pass a new database directory\n");
        return 1;
    }

    WSADATA winsock{};
    if (WSAStartup(MAKEWORD(2, 2), &winsock) != 0) {
        return 1;
    }

    auto* loop = event_base_new();
    if (loop == nullptr) {
        return 1;
    }
    event_base_free(loop);
    WSACleanup();

    google::protobuf::FileDescriptorProto message;
    message.set_name("windows-sdk-smoke.proto");
    if (message.SerializeAsString().empty()) {
        return 2;
    }

#ifdef NEBULA_SMOKE_GRPC
    auto credentials = grpc::SslCredentials(grpc::SslCredentialsOptions{});
    if (!credentials || !grpc::CreateChannel("localhost:1", credentials)) {
        return 5;
    }
#endif

    rocksdb::Options options;
    options.create_if_missing = true;
    rocksdb::DB* db = nullptr;
    auto status = rocksdb::DB::Open(options, path.string(), &db);
    if (!status.ok()) {
        fmt::print(stderr, "{}\n", status.ToString());
        return 3;
    }
    std::unique_ptr<rocksdb::DB> database(db);
    if (!database->Put(rocksdb::WriteOptions{}, "probe", "windows").ok()) {
        return 4;
    }
    database.reset();

    status = rocksdb::DB::Open(options, path.string(), &db);
    if (!status.ok()) {
        return 4;
    }
    database.reset(db);
    std::string value;
    status = database->Get(rocksdb::ReadOptions{}, "probe", &value);
    database.reset();
    if (!status.ok() || value != "windows") {
        return 4;
    }
    return rocksdb::DestroyDB(path.string(), options).ok() ? 0 : 4;
}
