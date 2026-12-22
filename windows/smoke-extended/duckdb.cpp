// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <duckdb/duckdb.h>

int main() {
    duckdb_database db = nullptr;
    duckdb_connection connection = nullptr;
    duckdb_result result{};
    if (duckdb_open(nullptr, &db) != DuckDBSuccess ||
        duckdb_connect(db, &connection) != DuckDBSuccess) {
        return 1;
    }
    const bool ok = duckdb_query(connection, "SELECT 42", &result) == DuckDBSuccess &&
                    duckdb_value_int64(&result, 0, 0) == 42;
    duckdb_destroy_result(&result);
    duckdb_disconnect(&connection);
    duckdb_close(&db);
    return ok ? 0 : 2;
}
