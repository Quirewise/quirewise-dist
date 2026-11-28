const std = @import("std");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});

    const module = b.addModule("quirewise", .{
        .root_source_file = b.path("src/quirewise.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
    });
    module.addObjectFile(b.path("lib/quirewise_capi.a"));

    const tests = b.addTest(.{
        .root_module = b.createModule(.{
            .root_source_file = b.path("src/quirewise.zig"),
            .target = target,
            .optimize = optimize,
            .link_libc = true,
        }),
    });
    tests.root_module.addObjectFile(b.path("lib/quirewise_capi.a"));
    const run_tests = b.addRunArtifact(tests);
    b.step("test", "Run the package tests").dependOn(&run_tests.step);
}
