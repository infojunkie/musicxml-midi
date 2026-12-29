import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;

public class FindRegisterCalls extends GhidraScript {
    public void run() throws Exception {
        StringBuilder sb = new StringBuilder();
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction call = it.next();
            if (!call.getMnemonicString().equalsIgnoreCase("CALL")) continue;
            if (call.getNumOperands() != 1) continue;
            Object[] objs = call.getOpObjects(0);
            Register target = null;
            for (Object o : objs) if (o instanceof Register) target = (Register)o;
            if (target == null) continue;
            // walk back up to 6 instructions within the same function
            Instruction prev = call.getPrevious();
            int steps = 0;
            while (prev != null && steps < 6) {
                String m = prev.getMnemonicString().toUpperCase();
                if (m.startsWith("MOV")) {
                    Object[] dst = prev.getOpObjects(0);
                    boolean writesTarget = false;
                    for (Object o : dst) if (o instanceof Register &&
                        ((Register)o).getName().equals(target.getName())) writesTarget = true;
                    if (writesTarget && prev.getNumOperands() >= 2) {
                        long disp = -1;
                        for (Object o : prev.getOpObjects(1))
                            if (o instanceof Scalar) disp = ((Scalar)o).getUnsignedValue();
                        if (disp >= 0) {
                            Function f = getFunctionContaining(call.getAddress());
                            sb.append(call.getAddress()).append(' ')
                              .append(call.toString()).append(" <- ")
                              .append(prev.getAddress()).append(' ')
                              .append(prev.toString()).append(' ')
                              .append(f == null ? "?" : f.getName()).append('\n');
                            break;
                        }
                    }
                }
                prev = prev.getPrevious();
                steps++;
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/register_calls.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote register_calls.txt chars=" + sb.length());
    }
}
