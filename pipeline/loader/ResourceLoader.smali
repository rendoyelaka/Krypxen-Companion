# ResourceLoader.smali — Custom Application class
# Decrypts resources.arsc.enc from assets at app startup
# Uses AES-256-GCM via javax.crypto

.class public Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/V7nQ2wR8pK;
.super Landroid/app/Application;
.source "SourceFile"

.field private static decryptedResources:[B


.method public constructor <init>()V
    .registers 1
    invoke-direct {p0}, Landroid/app/Application;-><init>()V
    return-void
.end method


# Called before any activity — decrypt resources here
.method public onCreate()V
    .registers 3

    invoke-super {p0}, Landroid/app/Application;->onCreate()V

    :try_start
    invoke-direct {p0}, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/V7nQ2wR8pK;->decryptResources()V
    :try_end
    .catch Ljava/lang/Exception; {:try_start .. :try_end} :catch

    return-void

    :catch
    move-exception v0
    # Log error but don't crash — stub resources.arsc handles boot
    const-string v1, "ResLoader"
    invoke-virtual {v0}, Ljava/lang/Exception;->getMessage()Ljava/lang/String;
    move-result-object v2
    invoke-static {v1, v2}, Landroid/util/Log;->e(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method


.method private decryptResources()V
    .registers 12

    # Open assets/resources.arsc.enc
    invoke-virtual {p0}, Landroid/app/Application;->getAssets()Landroid/content/res/AssetManager;
    move-result-object v0

    const-string v1, "resources.arsc.enc"
    invoke-virtual {v0, v1}, Landroid/content/res/AssetManager;->open(Ljava/lang/String;)Ljava/io/InputStream;
    move-result-object v2

    # Read all bytes from input stream
    invoke-direct {p0, v2}, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/V7nQ2wR8pK;->readAllBytes(Ljava/io/InputStream;)[B
    move-result-object v3

    invoke-virtual {v2}, Ljava/io/InputStream;->close()V

    # Extract IV (first 12 bytes) and ciphertext (rest)
    const/4 v4, 0x0
    const/16 v5, 0xc
    invoke-static {v3, v4, v5}, Ljava/util/Arrays;->copyOfRange([BII)[B
    move-result-object v4   # iv = 12 bytes

    array-length v5, v3
    const/16 v6, 0xc
    invoke-static {v3, v6, v5}, Ljava/util/Arrays;->copyOfRange([BII)[B
    move-result-object v5   # ciphertext = rest

    # Get key from KeyStore
    invoke-static {}, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/X9kR3mW2vL;->getKey()[B
    move-result-object v6

    # Build SecretKeySpec (AES)
    new-instance v7, Ljavax/crypto/spec/SecretKeySpec;
    const-string v8, "AES"
    invoke-direct {v7, v6, v8}, Ljavax/crypto/spec/SecretKeySpec;-><init>([BLjava/lang/String;)V

    # Build GCMParameterSpec (128-bit tag, iv)
    new-instance v8, Ljavax/crypto/spec/GCMParameterSpec;
    const/16 v9, 0x80
    invoke-direct {v8, v9, v4}, Ljavax/crypto/spec/GCMParameterSpec;-><init>(I[B)V

    # Decrypt
    const-string v9, "AES/GCM/NoPadding"
    invoke-static {v9}, Ljavax/crypto/Cipher;->getInstance(Ljava/lang/String;)Ljavax/crypto/Cipher;
    move-result-object v9

    const/4 v10, 0x2
    invoke-virtual {v9, v10, v7, v8}, Ljavax/crypto/Cipher;->init(ILjava/security/Key;Ljava/security/spec/AlgorithmParameterSpec;)V

    invoke-virtual {v9, v5}, Ljavax/crypto/Cipher;->doFinal([B)[B
    move-result-object v10

    # Store decrypted bytes
    sput-object v10, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/V7nQ2wR8pK;->decryptedResources:[B

    # Write to app's internal cache for resource loading
    invoke-virtual {p0}, Landroid/app/Application;->getCacheDir()Ljava/io/File;
    move-result-object v0

    new-instance v1, Ljava/io/File;
    const-string v2, "res.dat"
    invoke-direct {v1, v0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V

    new-instance v2, Ljava/io/FileOutputStream;
    invoke-direct {v2, v1}, Ljava/io/FileOutputStream;-><init>(Ljava/io/File;)V
    invoke-virtual {v2, v10}, Ljava/io/FileOutputStream;->write([B)V
    invoke-virtual {v2}, Ljava/io/FileOutputStream;->close()V

    return-void
.end method


# Helper: read all bytes from InputStream
.method private readAllBytes(Ljava/io/InputStream;)[B
    .registers 6

    new-instance v0, Ljava/io/ByteArrayOutputStream;
    invoke-direct {v0}, Ljava/io/ByteArrayOutputStream;-><init>()V

    const/16 v1, 0x2000
    new-array v1, v1, [B

    :read_loop
    invoke-virtual {p1, v1}, Ljava/io/InputStream;->read([B)I
    move-result v2

    const/4 v3, -0x1
    if-eq v2, v3, :read_done

    const/4 v3, 0x0
    invoke-virtual {v0, v1, v3, v2}, Ljava/io/ByteArrayOutputStream;->write([BII)V
    goto :read_loop

    :read_done
    invoke-virtual {v0}, Ljava/io/ByteArrayOutputStream;->toByteArray()[B
    move-result-object v2
    return-object v2
.end method


# Static accessor for decrypted resources
.method public static getDecryptedResources()[B
    .registers 1
    sget-object v0, Lcom/skyforge/cloudsync/qpZtIrydsou_a_d_bZjZZQ7BVtPA/V7nQ2wR8pK;->decryptedResources:[B
    return-object v0
.end method
