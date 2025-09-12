# IMPORTANT: See
# https://gnome.pages.gitlab.gnome.org/librsvg/devel-docs/ci.html#container-image-version

source ./ci/env.sh

set -eu
export CARGO_HOME='/usr/local/cargo'

rustup component add clippy
rustup component add rustfmt
cargo install --force --locked cargo-c --version 0.10.12
cargo install --version ^1.0 gitlab_clippy
cargo install --locked --force cargo-deny --version 0.16.1
# cargo install --force cargo-outdated
