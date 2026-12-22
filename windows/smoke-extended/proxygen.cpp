// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <folly/portability/Sockets.h>
#include <glog/logging.h>
#include <proxygen/httpserver/HTTPServer.h>
#include <proxygen/httpserver/RequestHandlerFactory.h>
#include <proxygen/httpserver/ResponseBuilder.h>

#include <cstdlib>

namespace {

class Handler final : public proxygen::RequestHandler {
 public:
    void onRequest(std::unique_ptr<proxygen::HTTPMessage>) noexcept override {}
    void onBody(std::unique_ptr<folly::IOBuf>) noexcept override {}
    void onUpgrade(proxygen::UpgradeProtocol) noexcept override {}

    void onEOM() noexcept override {
        proxygen::ResponseBuilder(downstream_)
            .status(200, "OK")
            .body("windows-proxygen")
            .sendWithEOM();
    }

    void requestComplete() noexcept override { delete this; }
    void onError(proxygen::ProxygenError) noexcept override { delete this; }
};

class Factory final : public proxygen::RequestHandlerFactory {
 public:
    void onServerStart(folly::EventBase*) noexcept override {}
    void onServerStop() noexcept override {}
    proxygen::RequestHandler* onRequest(proxygen::RequestHandler*,
                                       proxygen::HTTPMessage*) noexcept override {
        return new Handler;
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        return 1;
    }
    WSADATA data{};
    if (WSAStartup(MAKEWORD(2, 2), &data) != 0) {
        return 2;
    }
    google::InitGoogleLogging(argv[0]);
    proxygen::HTTPServerOptions options;
    options.threads = 1;
    options.idleTimeout = std::chrono::seconds(10);
    options.handlerFactories = proxygen::RequestHandlerChain().addThen<Factory>().build();
    proxygen::HTTPServer server(std::move(options));
    server.bind({{folly::SocketAddress("127.0.0.1", std::atoi(argv[1]), true),
                  proxygen::HTTPServer::Protocol::HTTP}});
    server.start();
    WSACleanup();
}
