# KeyStore.smali — Obfuscated AES-256-GCM key storage
# Key is split across multiple static fields and reassembled at runtime
# Class name matches app's obfuscation style

.class public final Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;
.super Ljava/lang/Object;
.source "SourceFile"


# Static fields — key fragments (populated by encrypt_resources.py at build time)
.field private static final a:[B
.field private static final b:[B
.field private static final c:[B
.field private static final d:[B


.method static constructor <clinit>()V
    .registers 5

    # Fragment a (8 bytes) — PLACEHOLDER: replaced at build time
    const/16 v0, 0x8
    new-array v0, v0, [B
    fill-array-data v0, :array_a
    sput-object v0, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->a:[B

    # Fragment b (8 bytes)
    const/16 v0, 0x8
    new-array v0, v0, [B
    fill-array-data v0, :array_b
    sput-object v0, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->b:[B

    # Fragment c (8 bytes)
    const/16 v0, 0x8
    new-array v0, v0, [B
    fill-array-data v0, :array_c
    sput-object v0, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->c:[B

    # Fragment d (8 bytes)
    const/16 v0, 0x8
    new-array v0, v0, [B
    fill-array-data v0, :array_d
    sput-object v0, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->d:[B

    return-void

    :array_a
    .array-data 1
        0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t
    .end array-data

    :array_b
    .array-data 1
        0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t
    .end array-data

    :array_c
    .array-data 1
        0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t
    .end array-data

    :array_d
    .array-data 1
        0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t
    .end array-data
.end method


# getKey() — reassembles the 32-byte AES-256 key from fragments
.method public static getKey()[B
    .registers 6

    # Allocate 32-byte array
    const/16 v0, 0x20
    new-array v0, v0, [B

    # Copy fragment a → offset 0
    sget-object v1, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->a:[B
    const/4 v2, 0x0
    const/4 v3, 0x0
    const/16 v4, 0x8
    invoke-static {v1, v2, v0, v3, v4}, Ljava/lang/System;->arraycopy(Ljava/lang/Object;ILjava/lang/Object;II)V

    # Copy fragment b → offset 8
    sget-object v1, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->b:[B
    const/4 v2, 0x0
    const/16 v3, 0x8
    const/16 v4, 0x8
    invoke-static {v1, v2, v0, v3, v4}, Ljava/lang/System;->arraycopy(Ljava/lang/Object;ILjava/lang/Object;II)V

    # Copy fragment c → offset 16
    sget-object v1, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->c:[B
    const/4 v2, 0x0
    const/16 v3, 0x10
    const/16 v4, 0x8
    invoke-static {v1, v2, v0, v3, v4}, Ljava/lang/System;->arraycopy(Ljava/lang/Object;ILjava/lang/Object;II)V

    # Copy fragment d → offset 24
    sget-object v1, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->d:[B
    const/4 v2, 0x0
    const/16 v3, 0x18
    const/16 v4, 0x8
    invoke-static {v1, v2, v0, v3, v4}, Ljava/lang/System;->arraycopy(Ljava/lang/Object;ILjava/lang/Object;II)V

    return-object v0
.end method
