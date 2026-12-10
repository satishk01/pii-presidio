#!/usr/bin/env bash
# Compile the local SDK + this sample and run it.
# Requires: JDK 11+. Downloads Jackson jars on first run.
set -euo pipefail
cd "$(dirname "$0")"

JACKSON_VER=2.17.2
LIB=../../sdks/java/lib
mkdir -p "$LIB" out

for artifact in jackson-databind jackson-core jackson-annotations; do
  jar="$LIB/${artifact}-${JACKSON_VER}.jar"
  if [ ! -f "$jar" ]; then
    echo "downloading ${artifact} ${JACKSON_VER}"
    curl -sfL -o "$jar" \
      "https://repo1.maven.org/maven2/com/fasterxml/jackson/core/${artifact}/${JACKSON_VER}/${artifact}-${JACKSON_VER}.jar"
  fi
done

CP="$LIB/jackson-databind-${JACKSON_VER}.jar:$LIB/jackson-core-${JACKSON_VER}.jar:$LIB/jackson-annotations-${JACKSON_VER}.jar"

echo "compiling SDK + sample"
javac -cp "$CP" -d out \
  ../../sdks/java/src/main/java/com/presidio/client/*.java Sample.java

echo "running"
java -cp "out:$CP" Sample
