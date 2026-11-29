export function transposeF32LeWords(input, rows, columns) {
  if (!(input instanceof Uint8Array) || !Number.isInteger(rows) ||
      !Number.isInteger(columns) || rows <= 0 || columns <= 0 ||
      input.length !== rows * columns * 4) throw new Error("invalid fixed F32LE matrix");
  const output = new Uint8Array(input.length);
  for (let row = 0; row < rows; row++) {
    for (let column = 0; column < columns; column++) {
      const from = (row * columns + column) * 4;
      const to = (column * rows + row) * 4;
      for (let byte = 0; byte < 4; byte++) output[to + byte] = input[from + byte];
    }
  }
  return output;
}
