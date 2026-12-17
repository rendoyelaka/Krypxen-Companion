#!/usr/bin/env python3
"""
encrypt_resources.py — Main pipeline script
Encrypts resources.arsc with AES-256-GCM and rebuilds the APK.

Usage: python3 encrypt_resources.py <input.apk> <output_dir> <apktool_jar>
"""

import os
import sys
import shutil
import subprocess
import secrets
import struct
import re
from pathlib import Path

# AES-256-GCM encryption
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def log(msg):
    print(f"[*] {msg}")


def error(msg):
    print(f"[!] ERROR: {msg}")
    sys.exit(1)


def run_cmd(cmd, desc=""):
    """Run shell command, exit on failure"""
    if desc:
        log(desc)
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        error(f"Command failed: {cmd}\nSTDOUT: {result.stdout[-2000:]}\nSTDERR: {result.stderr[-2000:]}")
    return result.stdout


def generate_key():
    """Generate a random 32-byte AES-256 key"""
    return secrets.token_bytes(32)


def encrypt_file(input_path, output_path, key):
    """Encrypt file with AES-256-GCM. Format: [12-byte IV][ciphertext+tag]"""
    aesgcm = AESGCM(key)
    iv = secrets.token_bytes(12)  # 96-bit IV for GCM

    with open(input_path, "rb") as f:
        plaintext = f.read()

    ciphertext = aesgcm.encrypt(iv, plaintext, None)

    with open(output_path, "wb") as f:
        f.write(iv + ciphertext)

    log(f"Encrypted {len(plaintext)} bytes → {len(iv + ciphertext)} bytes")
    return iv


def key_to_smali_array(key_bytes, offset, length):
    """Convert key bytes to smali .array-data format"""
    chunk = key_bytes[offset:offset + length]
    # Smali .array-data 1 uses signed bytes (-128 to 127)
    vals = []
    for b in chunk:
        sb = b if b < 128 else b - 256
        vals.append(f"{sb:#x}t" if sb >= 0 else f"-{abs(sb):#x}t")
    return " ".join(vals)


def patch_keystore_smali(template_path, output_path, key):
    """Replace placeholder key fragments in KeyStore.smali with real key"""
    with open(template_path, "r") as f:
        content = f.read()

    # Replace each array_X placeholder with real key fragment
    fragments = {
        ":array_a": (0, 8),
        ":array_b": (8, 8),
        ":array_c": (16, 8),
        ":array_d": (24, 8),
    }

    for label, (offset, length) in fragments.items():
        hex_line = key_to_smali_array(key, offset, length)
        # Replace the placeholder line after each label
        pattern = rf"({label}\n\s+\.array-data 1\n\s+)0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t 0x0t"
        replacement = rf"\g<1>{hex_line}"
        content = re.sub(pattern, replacement, content)

    with open(output_path, "w") as f:
        f.write(content)

    log("KeyStore.smali patched with encryption key")


def patch_manifest(manifest_path):
    """Add custom Application class to AndroidManifest.xml"""
    with open(manifest_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Add android:name to <application> tag
    app_class = "com.skyforge.cloudsync.qpZtIrydsou_a_d_bZjZZQ7BVtPA.V7nQ2wR8pK"

    if 'android:name="' in content.split("<application")[1].split(">")[0]:
        # Already has an Application class — replace it
        content = re.sub(
            r'(<application[^>]*?)android:name="[^"]*"',
            rf'\1android:name="{app_class}"',
            content
        )
    else:
        # No Application class — add it
        content = content.replace(
            "<application ",
            f'<application android:name="{app_class}" '
        )

    # Ensure extractNativeLibs is true (needed for proper lib loading)
    if 'android:extractNativeLibs="false"' in content:
        content = content.replace(
            'android:extractNativeLibs="false"',
            'android:extractNativeLibs="true"'
        )

    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(content)

    log("AndroidManifest.xml patched with ResourceLoader Application class")


def build_stub_project(decoded_dir, apktool_jar):
    """
    Build a stub resources.arsc by stripping the decoded project
    to only manifest-required resources, then rebuilding.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stub"))
    from build_stub import build_stub_resources

    stub_output = os.path.join(os.path.dirname(decoded_dir), "stub_output")
    stub_dir = build_stub_resources(decoded_dir, stub_output)

    # Build the stub project with apktool to get resources.arsc
    stub_apk = os.path.join(stub_output, "stub.apk")
    os.makedirs(stub_output, exist_ok=True)

    run_cmd(
        f'java -jar {apktool_jar} b "{stub_dir}" -o "{stub_apk}"',
        "Building stub resources.arsc via apktool"
    )

    # Extract resources.arsc from stub APK
    stub_arsc = os.path.join(stub_output, "resources.arsc")
    run_cmd(f'unzip -o "{stub_apk}" resources.arsc -d "{stub_output}"')

    if not os.path.exists(stub_arsc):
        error("Failed to extract stub resources.arsc")

    size = os.path.getsize(stub_arsc)
    log(f"Stub resources.arsc built: {size} bytes")
    return stub_arsc


def main():
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} <input.apk> <output_dir> <apktool_jar>")
        sys.exit(1)

    input_apk = os.path.abspath(sys.argv[1])
    output_dir = os.path.abspath(sys.argv[2])
    apktool_jar = os.path.abspath(sys.argv[3])

    if not os.path.exists(input_apk):
        error(f"Input APK not found: {input_apk}")
    if not os.path.exists(apktool_jar):
        error(f"apktool.jar not found: {apktool_jar}")

    os.makedirs(output_dir, exist_ok=True)

    work_dir = os.path.join(output_dir, "work")
    if os.path.exists(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(work_dir)

    pipeline_dir = os.path.dirname(os.path.abspath(__file__))

    # ========================================
    # Step 1: Decode APK
    # ========================================
    decoded_dir = os.path.join(work_dir, "decoded")
    run_cmd(
        f'java -jar {apktool_jar} d "{input_apk}" -o "{decoded_dir}" -f',
        "Step 1: Decoding APK"
    )

    # ========================================
    # Step 2: Extract and encrypt resources.arsc
    # ========================================
    log("Step 2: Encrypting resources.arsc")

    # Get original resources.arsc from APK (binary, not decoded)
    original_arsc = os.path.join(work_dir, "resources.arsc")
    run_cmd(f'unzip -o "{input_apk}" resources.arsc -d "{work_dir}"')

    if not os.path.exists(original_arsc):
        error("resources.arsc not found in APK")

    orig_size = os.path.getsize(original_arsc)
    log(f"Original resources.arsc: {orig_size} bytes")

    # Generate key and encrypt
    key = generate_key()
    encrypted_arsc = os.path.join(work_dir, "resources.arsc.enc")
    encrypt_file(original_arsc, encrypted_arsc, key)

    # ========================================
    # Step 3: Build stub resources.arsc
    # ========================================
    log("Step 3: Building stub resources.arsc")
    stub_arsc = build_stub_project(decoded_dir, apktool_jar)

    # ========================================
    # Step 4: Inject loader smali classes
    # ========================================
    log("Step 4: Injecting loader classes")

    # Create loader package directory
    loader_pkg = os.path.join(
        decoded_dir, "smali", "com", "skyforge", "cloudsync",
        "qpZtIrydsou_a_d_bZjZZQ7BVtPA"
    )
    os.makedirs(loader_pkg, exist_ok=True)

    # Patch and copy KeyStore.smali with real key
    keystore_template = os.path.join(pipeline_dir, "loader", "KeyStore.smali")
    keystore_output = os.path.join(loader_pkg, "X9kR3mW2vL.smali")
    patch_keystore_smali(keystore_template, keystore_output, key)

    # Copy ResourceLoader.smali
    shutil.copy2(
        os.path.join(pipeline_dir, "loader", "ResourceLoader.smali"),
        os.path.join(loader_pkg, "V7nQ2wR8pK.smali")
    )

    # ========================================
    # Step 5: Add encrypted resources to assets
    # ========================================
    log("Step 5: Adding encrypted resources to assets")
    assets_dir = os.path.join(decoded_dir, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    shutil.copy2(encrypted_arsc, os.path.join(assets_dir, "resources.arsc.enc"))

    # ========================================
    # Step 6: Patch AndroidManifest.xml
    # ========================================
    log("Step 6: Patching AndroidManifest.xml")
    manifest_path = os.path.join(decoded_dir, "AndroidManifest.xml")
    patch_manifest(manifest_path)

    # ========================================
    # Step 7: Rebuild APK
    # ========================================
    rebuilt_apk = os.path.join(work_dir, "rebuilt.apk")
    run_cmd(
        f'java -jar {apktool_jar} b "{decoded_dir}" -o "{rebuilt_apk}"',
        "Step 7: Rebuilding APK"
    )

    # ========================================
    # Step 8: Replace resources.arsc with stub
    # ========================================
    log("Step 8: Replacing resources.arsc with stub")

    # Use zip to replace resources.arsc inside the rebuilt APK
    # First, delete original resources.arsc from rebuilt APK
    run_cmd(f'zip -d "{rebuilt_apk}" resources.arsc')

    # Add stub resources.arsc
    stub_copy = os.path.join(work_dir, "resources.arsc")
    shutil.copy2(stub_arsc, stub_copy)

    cwd = os.getcwd()
    os.chdir(work_dir)
    run_cmd(f'zip -0 "{rebuilt_apk}" resources.arsc')
    os.chdir(cwd)

    # ========================================
    # Step 9: Zipalign
    # ========================================
    aligned_apk = os.path.join(work_dir, "aligned.apk")

    # Check for zipalign
    zipalign_path = shutil.which("zipalign")
    if not zipalign_path:
        # Try common locations
        for path in ["/usr/bin/zipalign", "/usr/local/bin/zipalign"]:
            if os.path.exists(path):
                zipalign_path = path
                break

    if zipalign_path:
        run_cmd(
            f'"{zipalign_path}" -f 4 "{rebuilt_apk}" "{aligned_apk}"',
            "Step 9: Zipaligning APK"
        )
    else:
        log("Step 9: zipalign not found — skipping (APK may need manual alignment)")
        shutil.copy2(rebuilt_apk, aligned_apk)

    # ========================================
    # Step 10: Sign APK
    # ========================================
    log("Step 10: Signing APK")

    final_apk = os.path.join(output_dir, "KrypXen_Companion_protected.apk")

    # Generate a debug keystore if none exists
    keystore_path = os.path.join(work_dir, "debug.keystore")
    if not os.path.exists(keystore_path):
        run_cmd(
            f'keytool -genkey -v -keystore "{keystore_path}" '
            f'-storepass android -alias androiddebugkey -keypass android '
            f'-keyalg RSA -keysize 2048 -validity 10000 '
            f'-dname "CN=Debug, OU=Debug, O=Debug, L=Debug, ST=Debug, C=US"',
            "Generating debug keystore"
        )

    # Sign with apksigner or jarsigner
    apksigner_path = shutil.which("apksigner")
    if apksigner_path:
        run_cmd(
            f'"{apksigner_path}" sign --ks "{keystore_path}" '
            f'--ks-pass pass:android --key-pass pass:android '
            f'--out "{final_apk}" "{aligned_apk}"',
            "Signing with apksigner"
        )
    else:
        # Fallback to jarsigner
        shutil.copy2(aligned_apk, final_apk)
        run_cmd(
            f'jarsigner -verbose -sigalg SHA256withRSA -digestalg SHA-256 '
            f'-keystore "{keystore_path}" -storepass android '
            f'-keypass android "{final_apk}" androiddebugkey',
            "Signing with jarsigner"
        )

    # ========================================
    # Done
    # ========================================
    final_size = os.path.getsize(final_apk)
    log("=" * 50)
    log("PIPELINE COMPLETE")
    log(f"Input:  {input_apk} ({os.path.getsize(input_apk)} bytes)")
    log(f"Output: {final_apk} ({final_size} bytes)")
    log(f"Original resources.arsc: {orig_size} bytes")
    log(f"Stub resources.arsc: {os.path.getsize(stub_arsc)} bytes")
    log(f"Encrypted resources: {os.path.getsize(encrypted_arsc)} bytes")
    log("=" * 50)

    # Security: wipe key from memory
    key = b'\x00' * 32


if __name__ == "__main__":
    main()
