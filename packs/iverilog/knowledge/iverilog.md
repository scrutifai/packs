# Icarus Verilog

- Compile: `iverilog -g2012 -o sim.vvp design.v testbench.v`.
- Run: `vvp sim.vvp`.
- Waves: put `$dumpfile("waves.vcd"); $dumpvars(0, testbench);` in the testbench. The file `waves.vcd` opens in
  GTKWave, which is one of ScrutifAI's own packs.
