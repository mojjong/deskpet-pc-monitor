plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.mojjong.deskpet"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.mojjong.deskpet"
        minSdk = 26
        targetSdk = 35
        versionCode = 519
        versionName = "0.5.0-beta.19"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("androidx.core:core:1.13.1")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    testImplementation("junit:junit:4.13.2")
}

// The repository's root HTML is the single source of truth.
val syncDeskPetHtml by tasks.registering(Copy::class) {
    from(rootProject.file("../index.html"))
    into("src/main/assets")
}
tasks.named("preBuild") { dependsOn(syncDeskPetHtml) }


