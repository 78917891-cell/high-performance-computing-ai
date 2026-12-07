#include "napi/native_api.h"

#include <cmath>

// 纯计算内核：与 rust-web-starter 的 kernel.rs 一一对应。
// 上层 ArkTS 只负责 UI，所有计算都留在 C++。

static napi_value AxpyBenchmark(napi_env env, napi_callback_info info) {
    size_t argc = 1;
    napi_value args[1] = {nullptr};
    napi_get_cb_info(env, info, &argc, args, nullptr, nullptr);

    int32_t n = 0;
    napi_get_value_int32(env, args[0], &n);
    if (n <= 0) {
        n = 1;
    }

    const double a = 2.0;
    const double b = 1.0;
    double checksum = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        const double x = static_cast<double>(i) * 0.5;
        checksum += a * x + b;
    }

    napi_value result = nullptr;
    napi_create_double(env, checksum, &result);
    return result;
}

static napi_value Norm2(napi_env env, napi_callback_info info) {
    size_t argc = 2;
    napi_value args[2] = {nullptr, nullptr};
    napi_get_cb_info(env, info, &argc, args, nullptr, nullptr);

    double x = 0.0;
    double y = 0.0;
    napi_get_value_double(env, args[0], &x);
    napi_get_value_double(env, args[1], &y);

    napi_value result = nullptr;
    napi_create_double(env, std::sqrt(x * x + y * y), &result);
    return result;
}

static napi_value Clamped(napi_env env, napi_callback_info info) {
    size_t argc = 3;
    napi_value args[3] = {nullptr, nullptr, nullptr};
    napi_get_cb_info(env, info, &argc, args, nullptr, nullptr);

    double v = 0.0;
    double lo = 0.0;
    double hi = 0.0;
    napi_get_value_double(env, args[0], &v);
    napi_get_value_double(env, args[1], &lo);
    napi_get_value_double(env, args[2], &hi);

    double out = v;
    if (out < lo) {
        out = lo;
    }
    if (out > hi) {
        out = hi;
    }

    napi_value result = nullptr;
    napi_create_double(env, out, &result);
    return result;
}

EXTERN_C_START
static napi_value Init(napi_env env, napi_value exports) {
    napi_property_descriptor desc[] = {
        {"axpyBenchmark", nullptr, AxpyBenchmark, nullptr, nullptr, nullptr, napi_default, nullptr},
        {"norm2", nullptr, Norm2, nullptr, nullptr, nullptr, napi_default, nullptr},
        {"clamped", nullptr, Clamped, nullptr, nullptr, nullptr, napi_default, nullptr},
    };
    napi_define_properties(env, exports, sizeof(desc) / sizeof(desc[0]), desc);
    return exports;
}
EXTERN_C_END

static napi_module entryModule = {
    .nm_version = 1,
    .nm_flags = 0,
    .nm_filename = nullptr,
    .nm_register_func = Init,
    .nm_modname = "entry",
    .nm_priv = nullptr,
    .reserved = {0},
};

extern "C" __attribute__((constructor)) void RegisterEntryModule(void) {
    napi_module_register(&entryModule);
}
