import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Your own signing key (never committed): android/keystore/keystore.properties with
// storeFile, storePassword, keyAlias and keyPassword. Without it the normal Android debug key is used.
val keyFile = rootProject.file("keystore/keystore.properties")
val key = Properties().apply { if (keyFile.exists()) keyFile.inputStream().use { load(it) } }

android {
    namespace = "com.infernicantavit.translator"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.infernicantavit.translator"
        minSdk = 28
        targetSdk = 35
        versionCode = 2
        versionName = "1.1"
    }

    signingConfigs {
        if (keyFile.exists()) create("own") {
            // The same key every build, so updates install over the top.
            storeFile = rootProject.file("keystore/" + key.getProperty("storeFile"))
            storePassword = key.getProperty("storePassword")
            keyAlias = key.getProperty("keyAlias")
            keyPassword = key.getProperty("keyPassword")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName(if (keyFile.exists()) "own" else "debug")
        }
        debug { signingConfig = signingConfigs.getByName(if (keyFile.exists()) "own" else "debug") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    lint { checkReleaseBuilds = false; abortOnError = false }
}
