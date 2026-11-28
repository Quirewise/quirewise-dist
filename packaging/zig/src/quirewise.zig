const std = @import("std");

/// Minimal Zig binding to the bundled Quirewise C API.
///
/// The package links a single static archive that already contains the native
/// providers, so a consumer only needs this module.

pub const qwc_read_json: c_int = 0;
pub const qwc_read_text: c_int = 1;

pub extern "c" fn qwc_version() [*:0]const u8;
pub extern "c" fn qwc_api_version() c_int;
pub extern "c" fn qwc_register_all() c_int;
pub extern "c" fn qwc_providers_json(
    out_json: *?[*:0]u8,
    out_error: *?[*:0]u8,
) c_int;
pub extern "c" fn qwc_read_file(
    path: [*:0]const u8,
    format_hint: ?[*:0]const u8,
    repair: ?[*:0]const u8,
    mode: c_int,
    first_page: c_long,
    last_page: c_long,
    has_pages: c_int,
    out: *?[*:0]u8,
    out_error: *?[*:0]u8,
) c_int;
pub extern "c" fn qwc_convert_file(
    in_path: [*:0]const u8,
    format_hint: ?[*:0]const u8,
    target: [*:0]const u8,
    out_path: [*:0]const u8,
    profile: ?[*:0]const u8,
    overwrite: c_int,
    out_error: *?[*:0]u8,
) c_int;
pub extern "c" fn qwc_string_free(text: ?[*:0]u8) void;

pub const Error = error{
    QuirewiseFailed,
};

pub fn version() []const u8 {
    return std.mem.span(qwc_version());
}

pub fn apiVersion() c_int {
    return qwc_api_version();
}

pub fn registerAll() c_int {
    return qwc_register_all();
}

fn check(status: c_int, message: ?[*:0]u8) Error!void {
    defer if (message) |text| qwc_string_free(text);
    if (status != 0) {
        return error.QuirewiseFailed;
    }
}

/// Returns the provider capability matrix as an owned JSON string.
pub fn providersJson(allocator: std.mem.Allocator) ![]u8 {
    var json: ?[*:0]u8 = null;
    var message: ?[*:0]u8 = null;
    try check(qwc_providers_json(&json, &message), message);
    defer qwc_string_free(json);
    return allocator.dupe(u8, std.mem.span(json.?));
}

/// Reads `path` and returns the canonical IR JSON as an owned string.
pub fn readJson(allocator: std.mem.Allocator, path: [:0]const u8) ![]u8 {
    var output: ?[*:0]u8 = null;
    var message: ?[*:0]u8 = null;
    const status = qwc_read_file(path, null, null, qwc_read_json, 0, 0, 0,
        &output, &message);
    try check(status, message);
    defer qwc_string_free(output);
    return allocator.dupe(u8, std.mem.span(output.?));
}

/// Reads `path` and returns the plain-text projection as an owned string.
pub fn readText(allocator: std.mem.Allocator, path: [:0]const u8) ![]u8 {
    var output: ?[*:0]u8 = null;
    var message: ?[*:0]u8 = null;
    const status = qwc_read_file(path, null, null, qwc_read_text, 0, 0, 0,
        &output, &message);
    try check(status, message);
    defer qwc_string_free(output);
    return allocator.dupe(u8, std.mem.span(output.?));
}

/// Converts `input` to `target`, writing `output` atomically.
pub fn convert(
    input: [:0]const u8,
    target: [:0]const u8,
    output: [:0]const u8,
) !void {
    var message: ?[*:0]u8 = null;
    const status = qwc_convert_file(input, null, target, output, null, 1,
        &message);
    try check(status, message);
}

test "version and provider matrix" {
    try std.testing.expect(version().len > 0);
    const json = try providersJson(std.testing.allocator);
    defer std.testing.allocator.free(json);
    try std.testing.expect(std.mem.indexOf(u8, json, "\"pdf\"") != null);
}
