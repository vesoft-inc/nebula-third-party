// Copyright (c) 2026 vesoft inc. All rights reserved.

#include <faiss/IndexFlat.h>
#include <faiss/utils/distances.h>
#include <omp.h>

int main() {
    omp_set_num_threads(2);
    faiss::distance_compute_blas_threshold = 0;
    faiss::IndexFlatL2 index(2);
    const float points[] = {0, 0, 2, 2, 4, 4};
    index.add(3, points);
    const float query[] = {2, 3};
    float distances[2]{};
    faiss::idx_t ids[2]{};
    index.search(1, query, 2, distances, ids);
    return ids[0] == 1 && ids[1] == 2 && distances[0] == 1 && distances[1] == 5 ? 0 : 1;
}
